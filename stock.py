import tkinter as tk
import yfinance as yf
import requests
from datetime import datetime
from bs4 import BeautifulSoup

class InvestmentState:
    def __init__(self):
        self.schd_amount = 100.0
        self.tqqq_amount = 0.0
        self.month_counter = 0
        self.last_update_month = None

investment_state = InvestmentState()

COLOR_BEARISH = "#FF0000"  # Red
COLOR_BULLISH = "#00FF00"  # Green
COLOR_NEUTRAL = "#FFD700"  # Goldish

UPDATE_INTERVAL_MS = 60000  # 1 minute

fgi_color_map = {
    "Extreme Fear (Possible Buy Signal)": "#FF6347",
    "Fear (Possible Buy Signal)": "#FFA500",
    "Neutral (Hold or Wait)": COLOR_NEUTRAL,
    "Greed (Possible Sell Signal)": "#32CD32",
    "Extreme Greed (Possible Sell Signal)": "#228B22",
    "N/A": COLOR_NEUTRAL
}

def get_qqq_data():
    try:
        qqq = yf.Ticker("QQQ")
        data = qqq.history(period="1d")
        if data.empty:
            return None, None
        qqq_price = data['Close'].iloc[-1]
        qqq_history = qqq.history(period="200d")['Close']
        if len(qqq_history) < 200:
            return None, None
        qqq_sma = qqq_history.mean()
        return qqq_price, qqq_sma
    except Exception:
        return None, None

def get_vix_data():
    try:
        vix = yf.Ticker("^VIX")
        data = vix.history(period="1d")
        if data.empty:
            return None
        return data['Close'].iloc[-1]
    except Exception:
        return None

def interpret_vix(vix):
    if vix is None:
        return "N/A", COLOR_NEUTRAL
    if vix < 15:
        return "Low Volatility (Bullish) Possible Sell Signal", COLOR_BULLISH
    elif vix < 25:
        return "Moderate Volatility (Neutral) Hold or Wait", COLOR_NEUTRAL
    else:
        return "High Volatility (Bearish) Possible Buy Signal", COLOR_BEARISH

def fetch_fgi():
    try:
url = 'https://feargreedmeter.com/'
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        fgi_element = soup.find('div', class_='text-center text-4xl font-semibold mb-1 text-white')
        if fgi_element:
            fgi_text = fgi_element.text.strip()
            return int(fgi_text) if fgi_text.isdigit() else None
        return None
    except Exception:
        return None

def fetch_pci():
    try:
url = 'https://ycharts.com/indicators/cboe_equity_put_call_ratio'
        headers = {"User-Agent": "Mozilla/5.0"}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, 'html.parser')
        td_elements = soup.find_all('td', class_='col-6')
        for td in td_elements:
            try:
                return float(td.text.strip().replace(',', ''))
            except ValueError:
                continue
        return None
    except Exception:
        return None

def interpret_fgi(fgi):
    if fgi is None:
        return "N/A"
    if fgi <= 25:
        return "Extreme Fear (Possible Buy Signal)"
    elif fgi <= 45:
        return "Fear (Possible Buy Signal)"
    elif fgi <= 55:
        return "Neutral (Hold or Wait)"
    elif fgi <= 75:
        return "Greed (Possible Sell Signal)"
    else:
        return "Extreme Greed (Possible Sell Signal)"

def interpret_pci(pci):
    if pci is None:
        return "N/A"
    if pci > 0.95:
        return "Bearish Sentiment (Possible Buy Signal)"
    elif pci < 0.65:
        return "Bullish Sentiment (Possible Sell Signal)"
    else:
        return "Neutral Sentiment (Hold or Wait)"

def is_last_trading_day_of_month():
    try:
        today = datetime.now().date()
        spy = yf.Ticker("SPY")
        hist = spy.history(period="1mo", interval="1d")
        trading_days = hist.index.date

        if len(trading_days) == 0:
            return False

        last_trading_day = max(trading_days)
        return today == last_trading_day
    except Exception as e:
        print(f"Error checking last trading day: {e}")
        return False

def is_new_month():
    now = datetime.now()
    if investment_state.last_update_month is None or now.month != investment_state.last_update_month:
        investment_state.last_update_month = now.month
        return True
    return False

def gradual_shift_schd_to_tqqq(qqq_price, qqq_sma):
    if qqq_price is None or qqq_sma is None:
        return "Data unavailable", 0
    if qqq_price < qqq_sma and is_new_month():
        investment_state.month_counter += 1
        shift_pct = min(investment_state.month_counter * 5, 100)
        total = investment_state.schd_amount + investment_state.tqqq_amount
        shift_amount = total * (shift_pct / 100)
        investment_state.schd_amount -= shift_amount
        investment_state.tqqq_amount += shift_amount
        return f"Shifted {shift_pct}% to TQQQ", investment_state.month_counter
    elif qqq_price >= qqq_sma:
        investment_state.month_counter = 0
        return "QQQ above SMA - counter reset", 0
    return "No action needed", investment_state.month_counter

def calculate_rsi(data, window=14):
    delta = data.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=window).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=window).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi.iloc[-1] if not rsi.empty else None

def get_smooth_price_color(price, sma):
    if price is None or sma is None:
        return COLOR_NEUTRAL

    diff_ratio = (price - sma) / sma
    max_diff = 0.05
    ratio = max(min(diff_ratio / max_diff, 1), -1)

    def interpolate_color(color1, color2, factor):
        def hex_to_rgb(hex_color):
            hex_color = hex_color.lstrip("#")
            return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        def rgb_to_hex(rgb):
            return "#%02x%02x%02x" % rgb
        rgb1 = hex_to_rgb(color1)
        rgb2 = hex_to_rgb(color2)
        interpolated = tuple(int(a + (b - a) * factor) for a, b in zip(rgb1, rgb2))
        return rgb_to_hex(interpolated)

    if ratio < 0:
        return interpolate_color(COLOR_NEUTRAL, COLOR_BEARISH, -ratio)
    else:
        return interpolate_color(COLOR_NEUTRAL, COLOR_BULLISH, ratio)

def update_widget():
    try:
        qqq_price, qqq_sma = get_qqq_data()
        fgi = fetch_fgi()
        pci = fetch_pci()
        vix = get_vix_data()
        spy_data = yf.Ticker("SPY").history(period="200d")["Close"]

        if spy_data is not None and not spy_data.empty:
            rsi_value = calculate_rsi(spy_data)
        else:
            rsi_value = None

        action, counter = gradual_shift_schd_to_tqqq(qqq_price, qqq_sma)

        price_color = get_smooth_price_color(qqq_price, qqq_sma)
        qqq_price_label.config(
            text=f"QQQ Price: {qqq_price:.2f}" if qqq_price is not None else "QQQ Price: N/A",
            fg=price_color
        )
        sma_label.config(
            text=f"200-day SMA: {qqq_sma:.2f}" if qqq_sma is not None else "200-day SMA: N/A",
            fg=COLOR_NEUTRAL
        )

        fgi_status = interpret_fgi(fgi)
        fgi_color = fgi_color_map.get(fgi_status, COLOR_NEUTRAL)
        fgi_label.config(
            text=f"Fear & Greed: {fgi} ({fgi_status})" if fgi is not None else "FGI: Unavailable",
            fg=fgi_color
        )

        pci_status = interpret_pci(pci)
        pci_color = (
            COLOR_BEARISH if "bearish" in pci_status.lower()
            else COLOR_BULLISH if "bullish" in pci_status.lower()
            else COLOR_NEUTRAL
        )
        pci_label.config(
            text=f"PCI: {pci:.2f} ({pci_status})" if pci is not None else "PCI: Unavailable",
            fg=pci_color
        )

        vix_status, vix_color = interpret_vix(vix)
        vix_label.config(
            text=f"VIX: {vix:.2f} ({vix_status})" if vix is not None else "VIX: Unavailable",
            fg=vix_color
        )

        if rsi_value is not None:
            if rsi_value < 30:
                rsi_status = "Oversold (Buy Signal)"
                rsi_color = COLOR_BEARISH
            elif rsi_value > 70:
                rsi_status = "Overbought (Sell Signal)"
                rsi_color = COLOR_BULLISH
            else:
                rsi_status = "Neutral"
                rsi_color = COLOR_NEUTRAL
            rsi_label.config(
                text=f"RSI: {rsi_value:.2f} ({rsi_status})",
                fg=rsi_color
            )
        else:
            rsi_label.config(text="RSI: Unavailable", fg=COLOR_NEUTRAL)

        allocation_text = (
            f"SCHD: {investment_state.schd_amount:.1f}%\n"
            f"TQQQ: {investment_state.tqqq_amount:.1f}%\n"
            f"Month Counter: {counter}"
        )
        schd_tqqq_label.config(text=allocation_text)
        action_label.config(text=action)

    except Exception as e:
        print(f"Error in update: {e}")

    root.after(UPDATE_INTERVAL_MS, update_widget)

# GUI setup
root = tk.Tk()
root.title("Market Sentiment Strategy")
root.configure(bg="black")

main_frame = tk.Frame(root, padx=20, pady=20, bg="black")
main_frame.grid(row=0, column=0, sticky="nsew")

widgets = [
    (0, "fgi_label", "Loading...", ("Helvetica", 14, "bold"), "#FFFFFF"),
    (1, "pci_label", "Loading...", ("Helvetica", 14), "#E0FFFF"),
    (2, "qqq_price_label", "Loading...", ("Helvetica", 14), "#FFFFFF"),
    (3, "sma_label", "Loading...", ("Helvetica", 14), COLOR_NEUTRAL),
    (4, "vix_label", "Loading...", ("Helvetica", 14, "bold"), "#FFFFFF"),
    (5, "rsi_label", "Loading...", ("Helvetica", 14), "#FFFFFF"),
    (6, "schd_tqqq_label", "Loading...", ("Helvetica", 14, "bold"), "#FFFFFF"),
    (7, "action_label", "Loading...", ("Helvetica", 14, "italic"), "#ADD8E6")
]

for row, name, text, font, color in widgets:
    label = tk.Label(
        main_frame,
        text=text,
        font=font,
        fg=color,
        bg="black",
        pady=5,
        anchor="center"
    )
    label.grid(row=row, column=0, sticky="ew", pady=5)
    globals()[name] = label

update_widget()
root.mainloop()
