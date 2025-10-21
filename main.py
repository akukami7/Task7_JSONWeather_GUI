
# Task7_JSONWeather_GUI — Tkinter приложение (Python 3.7+; зав-ть: requests)
# Окно: город, язык, единицы, дни; кнопки: "Показать", "Сохранить JSON", "Сохранить HTML", "Открыть отчёт"
# Вывод: текущая погода и таблица прогноза.

import json, webbrowser
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from pathlib import Path
from string import Template

from weather import make_session, geocode_city, fetch_weather, code_to_emoji
from utils import cache_get, cache_set, format_table

APP_DIR = Path(__file__).resolve().parent

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Погода — Open-Meteo (GUI)")
        self.geometry("900x600")
        self.minsize(860, 540)

        self._build_controls()
        self._build_output()

    def _build_controls(self):
        frm = ttk.LabelFrame(self, text="Параметры")
        frm.pack(fill="x", padx=8, pady=8)

        # city
        ttk.Label(frm, text="Город:").grid(row=0, column=0, sticky="w", padx=6, pady=6)
        self.city_var = tk.StringVar(value="Павлодар")
        ttk.Entry(frm, textvariable=self.city_var, width=30).grid(row=0, column=1, sticky="we", padx=6, pady=6)

        # language
        ttk.Label(frm, text="Язык:").grid(row=0, column=2, sticky="w", padx=6, pady=6)
        self.lang_var = tk.StringVar(value="ru")
        ttk.Combobox(frm, textvariable=self.lang_var, values=["ru","en","kk","tr","de","fr"], width=6, state="readonly").grid(row=0, column=3, padx=6, pady=6)

        # temp units
        ttk.Label(frm, text="Темп.:").grid(row=0, column=4, sticky="w", padx=6, pady=6)
        self.units_var = tk.StringVar(value="c")
        ttk.Combobox(frm, textvariable=self.units_var, values=["c","f"], width=4, state="readonly").grid(row=0, column=5, padx=6, pady=6)

        # wind units
        ttk.Label(frm, text="Ветер:").grid(row=0, column=6, sticky="w", padx=6, pady=6)
        self.wind_var = tk.StringVar(value="kmh")
        ttk.Combobox(frm, textvariable=self.wind_var, values=["kmh","ms"], width=6, state="readonly").grid(row=0, column=7, padx=6, pady=6)

        # days
        ttk.Label(frm, text="Дней:").grid(row=0, column=8, sticky="w", padx=6, pady=6)
        self.days_var = tk.IntVar(value=7)
        ttk.Spinbox(frm, from_=1, to=16, textvariable=self.days_var, width=5).grid(row=0, column=9, padx=6, pady=6)

        # hourly
        ttk.Label(frm, text="Часовые:").grid(row=0, column=10, sticky="w", padx=6, pady=6)
        self.hourly_var = tk.StringVar(value="no")
        ttk.Combobox(frm, textvariable=self.hourly_var, values=["no","yes"], width=6, state="readonly").grid(row=0, column=11, padx=6, pady=6)

        # buttons
        ttk.Button(frm, text="Показать", command=self.on_show).grid(row=0, column=12, padx=8, pady=6)
        ttk.Button(frm, text="Сохранить JSON", command=self.on_save_json).grid(row=0, column=13, padx=4, pady=6)
        ttk.Button(frm, text="Сохранить HTML", command=self.on_save_html).grid(row=0, column=14, padx=4, pady=6)
        ttk.Button(frm, text="Открыть отчёт", command=self.on_open_last_html).grid(row=0, column=15, padx=4, pady=6)

        for c in range(0, 16):
            frm.columnconfigure(c, weight=0)
        frm.columnconfigure(1, weight=1)

    def _build_output(self):
        # current weather
        cur_frame = ttk.LabelFrame(self, text="Сейчас")
        cur_frame.pack(fill="x", padx=8, pady=(0,8))
        self.cur_label = ttk.Label(cur_frame, text="—")
        self.cur_label.pack(anchor="w", padx=8, pady=6)

        # table area (Text + vertical scrollbar)
        tbl_frame = ttk.LabelFrame(self, text="Прогноз (дни)")
        tbl_frame.pack(fill="both", expand=True, padx=8, pady=(0,8))

        self.text = tk.Text(tbl_frame, wrap="none", height=20)
        vsb = ttk.Scrollbar(tbl_frame, orient="vertical", command=self.text.yview)
        hsb = ttk.Scrollbar(tbl_frame, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set, font=("Consolas", 10))

        self.text.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="we")

        tbl_frame.rowconfigure(0, weight=1)
        tbl_frame.columnconfigure(0, weight=1)

        self.last_html_path = None

    def on_show(self):
        city = self.city_var.get().strip()
        if not city:
            messagebox.showwarning("Ввод", "Укажите город.")
            return

        sess = make_session()
        # cache geocode: 24h
        city_key = f"geocode:{self.lang_var.get()}:{city.lower()}"
        meta = cache_get(city_key, ttl_seconds=24*3600)
        if meta is None:
            try:
                lat, lon, m = geocode_city(sess, city, self.lang_var.get())
                meta = {"lat": lat, "lon": lon, "label": (m.get('name') or city), "country": m.get('country')}
                cache_set(city_key, meta)
            except Exception as e:
                messagebox.showerror("Геокод", str(e)); return

        lat, lon = meta["lat"], meta["lon"]
        label = f"{meta.get('label','')}, {meta.get('country','')}".strip(", ")

        # cache weather: 15 min
        w_key = f"weather:{self.lang_var.get()}:{self.units_var.get()}:{self.wind_var.get()}:{self.days_var.get()}:auto:{city.lower()}" + (":h" if self.hourly_var.get()=="yes" else "")
        data = cache_get(w_key, ttl_seconds=15*60)
        if data is None:
            try:
                data = fetch_weather(sess, lat, lon, days=int(self.days_var.get()), lang=self.lang_var.get(),
                                     units=self.units_var.get(), wind_unit=self.wind_var.get(),
                                     hourly=(self.hourly_var.get()=="yes"), timezone="auto")
                cache_set(w_key, data)
            except Exception as e:
                messagebox.showerror("Погода", str(e)); return

        # Show current
        cur = data.get("current_weather", {}) or {}
        t_unit = "°C" if self.units_var.get()=='c' else "°F"
        w_unit = "км/ч" if self.wind_var.get()=='kmh' else "м/с"
        cur_txt = f"{label}  (lat {lat}, lon {lon})\nСейчас: {cur.get('temperature')}{t_unit}, ветер {cur.get('windspeed')} {w_unit} {code_to_emoji(cur.get('weathercode',0))}"
        self.cur_label.config(text=cur_txt)

        # Build table
        daily = data.get("daily", {}) or {}
        rows = []
        for i, d in enumerate(daily.get("time", [])):
            rows.append({
                "Date": d,
                "Min": daily.get("temperature_2m_min", [None]*999)[i],
                "Max": daily.get("temperature_2m_max", [None]*999)[i],
                "Precip(mm)": daily.get("precipitation_sum", [None]*999)[i],
                "Sunrise": (daily.get("sunrise", [None]*999)[i] or "").split("T")[-1],
                "Sunset": (daily.get("sunset", [None]*999)[i] or "").split("T")[-1],
            })
        table_text = format_table(rows, headers=["Date","Min","Max","Precip(mm)","Sunrise","Sunset"]) if rows else "—"
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", table_text)

        # auto-generate HTML (in project dir) so "Открыть отчёт" есть сразу
        out = APP_DIR / "report.html.out.html"
        html = Template((APP_DIR / "report.html").read_text(encoding="utf-8")).safe_substitute(
            lang=self.lang_var.get(),
            city_label=label,
            lat=data.get("latitude"),
            lon=data.get("longitude"),
            units_label="°C" if self.units_var.get()=='c' else "°F",
            wind_label="km/h" if self.wind_var.get()=="kmh" else "m/s",
            cur_temp=f"{cur.get('temperature')} " + ("°C" if self.units_var.get()=='c' else "°F"),
            cur_wind=cur.get("windspeed"),
            cur_code=code_to_emoji(cur.get("weathercode", 0)),
            days=len(rows),
            rows="\n".join([f"<tr><td>{r['Date']}</td><td>{r['Min']}</td><td>{r['Max']}</td><td>{r['Precip(mm)']}</td><td>{r['Sunrise']}</td><td>{r['Sunset']}</td></tr>" for r in rows]),
            labels_json=json.dumps([r["Date"] for r in rows], ensure_ascii=False),
            tmin_json=json.dumps([r["Min"] for r in rows], ensure_ascii=False),
            tmax_json=json.dumps([r["Max"] for r in rows], ensure_ascii=False),
        )
        out.write_text(html, encoding="utf-8")
        self.last_html_path = out

    def on_save_json(self):
        if not hasattr(self, "cur_label"):
            return
        # Re-run show to make sure we have data in cache and UI updated
        self.on_show()
        # The last fetched weather should be in cache; but for simplicity, prompt to save from a new call:
        path = filedialog.asksaveasfilename(title="Сохранить JSON", defaultextension=".json", filetypes=[("JSON","*.json")])
        if not path: return
        # Fetch again minimal (same params) to guarantee saved content
        try:
            city = self.city_var.get().strip()
            sess = make_session()
            lat, lon, _ = geocode_city(sess, city, self.lang_var.get())
            data = fetch_weather(sess, lat, lon, days=int(self.days_var.get()), lang=self.lang_var.get(),
                                 units=self.units_var.get(), wind_unit=self.wind_var.get(),
                                 hourly=(self.hourly_var.get()=="yes"), timezone="auto")
            Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            messagebox.showinfo("JSON", f"Сохранено: {Path(path).resolve()}")
        except Exception as e:
            messagebox.showerror("Сохранение JSON", str(e))

    def on_save_html(self):
        # Ensure we have a generated report
        if not self.last_html_path or not self.last_html_path.exists():
            self.on_show()
        path = filedialog.asksaveasfilename(title="Сохранить HTML", defaultextension=".html", filetypes=[("HTML","*.html")])
        if not path: return
        try:
            Path(path).write_text(self.last_html_path.read_text(encoding="utf-8"), encoding="utf-8")
            messagebox.showinfo("HTML", f"Сохранено: {Path(path).resolve()}")
        except Exception as e:
            messagebox.showerror("Сохранение HTML", str(e))

    def on_open_last_html(self):
        if not self.last_html_path or not self.last_html_path.exists():
            self.on_show()
        try:
            webbrowser.open(self.last_html_path.resolve().as_uri())
        except Exception as e:
            messagebox.showerror("Открытие", str(e))

def main():
    app = App()
    app.mainloop()

if __name__ == "__main__":
    main()
