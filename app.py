import os
import threading
import pandas as pd
import pandas_ta as ta
import numpy as np
from flask import Flask, render_template, jsonify, request
from binance.client import Client
from binance.exceptions import BinanceAPIException
import concurrent.futures
import google.generativeai as genai
from functools import lru_cache

# --- Konfigurasi Aplikasi ---
app = Flask(__name__)
# Klien Binance akan diinisialisasi nanti untuk menangani galat koneksi
binance_client = None

# --- Daftar Indikator ---
# Memilih sekitar 60 indikator yang beragam dari library pandas-ta
INDICATOR_LIST = [
    # Volume
    {"kind": "ad"}, {"kind": "adosc"}, {"kind": "aobv"}, {"kind": "cmf"},
    {"kind": "efi"}, {"kind": "eom"}, {"kind": "mfi"}, {"kind": "nvi"},
    {"kind": "obv"}, {"kind": "pvi"}, {"kind": "pvol"}, {"kind": "pvt"},
    # Volatility
    {"kind": "atr"}, {"kind": "bbands"}, {"kind": "donchian"}, {"kind": "kc"},
    {"kind": "massi"}, {"kind": "natr"}, {"kind": "true_range"},
    # Trend
    {"kind": "adx"}, {"kind": "aroon"}, {"kind": "cci"}, {"kind": "dpo"},
    {"kind": "ema", "length": 20}, {"kind": "ema", "length": 50}, {"kind": "ema", "length": 100},
    {"kind": "ichimoku"}, {"kind": "macd"}, {"kind": "psar"}, {"kind": "qstick"},
    {"kind": "sma", "length": 20}, {"kind": "sma", "length": 50}, {"kind": "sma", "length": 100},
    {"kind": "stc"}, {"kind": "supertrend"}, {"kind": "vortex"},
    # Momentum
    {"kind": "apo"}, {"kind": "bias"}, {"kind": "bop"}, {"kind": "brar"},
    {"kind": "cfo"}, {"kind": "cg"}, {"kind": "er"}, {"kind": "fisher"},
    {"kind": "mom"}, {"kind": "ppo"}, {"kind": "roc"}, {"kind": "rsi"},
    {"kind": "rsx"}, {"kind": "squeeze"}, {"kind": "stoch"}, {"kind": "stochrsi"},
    {"kind": "trix"}, {"kind": "tsi"}, {"kind": "uo"}, {"kind": "willr"},
    # Lainnya
    {"kind": "vwap"}, {"kind": "wcp"}
]

# --- Fungsi Bantuan Analisis ---

@lru_cache(maxsize=1)
def get_all_futures_pairs():
    """Mengambil semua pasangan dari pasar futures (USDT Perpetual)"""
    try:
        futures_info = binance_client.futures_exchange_info()
        # Filter hanya untuk pair dengan quote asset USDT dan status TRADING
        pairs = [
            s['symbol'] for s in futures_info['symbols']
            if s['quoteAsset'] == 'USDT' and s['status'] == 'TRADING' and not s['symbol'].endswith('_PERP')
        ]
        return pairs
    except BinanceAPIException as e:
        print(f"Error mengambil data pairs: {e}")
        return []

def get_candle_data(symbol, timeframe, limit=250):
    """Mengambil data candlestick untuk satu pasangan"""
    try:
        klines = binance_client.futures_klines(symbol=symbol, interval=timeframe, limit=limit)
        df = pd.DataFrame(klines, columns=[
            'timestamp', 'open', 'high', 'low', 'close', 'volume', 'close_time',
            'quote_asset_volume', 'number_of_trades', 'taker_buy_base_asset_volume',
            'taker_buy_quote_asset_volume', 'ignore'
        ])
        # Konversi kolom ke tipe data numerik
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df[col] = pd.to_numeric(df[col])
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        return df
    except BinanceAPIException as e:
        # print(f"Error mengambil klines untuk {symbol} {timeframe}: {e}")
        return None

def identify_support_resistance(df_50):
    """Identifikasi area support dan resistance dari 50 candle terakhir"""
    if df_50.empty:
        return {"support": "N/A", "resistance": "N/A"}

    support = df_50['low'].min()
    resistance = df_50['high'].max()

    # Logika yang lebih kompleks bisa ditambahkan di sini
    # misalnya mencari beberapa level support/resistance

    return {"support": f"{support:.4f}", "resistance": f"{resistance:.4f}"}

def identify_chart_patterns(df_50):
    """Identifikasi pola chart sederhana dari 50 candle terakhir"""
    if len(df_50) < 20:
        return "Data tidak cukup untuk identifikasi pola"

    # Ini adalah contoh identifikasi yang sangat sederhana
    # Analisis pola chart yang akurat memerlukan algoritma yang jauh lebih kompleks
    last_high = df_50['high'].iloc[-1]
    second_last_high = df_50['high'].iloc[-2]
    recent_highs = df_50['high'].tail(10).max()

    if last_high > recent_highs * 0.99 and second_last_high > recent_highs * 0.99:
        return "Potensi Double Top"

    last_low = df_50['low'].iloc[-1]
    second_last_low = df_50['low'].iloc[-2]
    recent_lows = df_50['low'].tail(10).min()

    if last_low < recent_lows * 1.01 and second_last_low < recent_lows * 1.01:
        return "Potensi Double Bottom"

    return "Tidak ada pola dominan yang teridentifikasi"

def identify_order_block(df):
    """Identifikasi candle order block terakhir"""
    if len(df) < 5:
        return "Data tidak cukup"

    # Logika sederhana untuk Order Block:
    # Bullish OB: Candle bearish terakhir sebelum pergerakan naik yang kuat.
    # Bearish OB: Candle bullish terakhir sebelum pergerakan turun yang kuat.

    # Mencari Bearish OB (candle bullish sebelum turun)
    for i in range(len(df) - 3, 2, -1):
        # Candle saat ini bullish, candle berikutnya bearish kuat
        if df['close'].iloc[i] > df['open'].iloc[i] and df['close'].iloc[i+1] < df['open'].iloc[i+1]:
            # Pergerakan turun signifikan
            if (df['high'].iloc[i] - df['close'].iloc[i+2]) > (df['high'].iloc[i] * 0.02):
                return f"Bearish Order Block di sekitar {df['high'].iloc[i]:.4f}"

    # Mencari Bullish OB (candle bearish sebelum naik)
    for i in range(len(df) - 3, 2, -1):
        # Candle saat ini bearish, candle berikutnya bullish kuat
        if df['close'].iloc[i] < df['open'].iloc[i] and df['close'].iloc[i+1] > df['open'].iloc[i+1]:
            # Pergerakan naik signifikan
            if (df['close'].iloc[i+2] - df['low'].iloc[i]) > (df['low'].iloc[i] * 0.02):
                return f"Bullish Order Block di sekitar {df['low'].iloc[i]:.4f}"

    return "Tidak ada Order Block jelas yang teridentifikasi"

def analyze_pair(pair):
    """Fungsi utama untuk menganalisa satu pasangan mata uang"""
    try:
        total_bullish = 0
        total_bearish = 0
        indicator_results = {}
        analysis_results = {}

        for tf in ['1h', '30m', '15m']:
            df = get_candle_data(pair, tf, limit=250)
            if df is None or df.empty:
                continue

            # Tambahkan semua indikator ke dataframe
            df.ta.strategy(INDICATOR_LIST, append=True)

            # Ambil nilai terakhir dari setiap indikator
            last_row = df.iloc[-1]
            tf_indicators = {}

            # --- Logika Sinyal Indikator (Contoh) ---
            # Ini adalah bagian yang paling subjektif dan kompleks.
            # Logika di bawah ini adalah penyederhanaan.

            # RSI
            rsi = last_row.get('RSI_14')
            if rsi is not None:
                tf_indicators['RSI(14)'] = f"{rsi:.2f}"
                if rsi > 70: total_bearish += 1
                elif rsi < 30: total_bullish += 1

            # MACD
            macd = last_row.get('MACD_12_26_9')
            macdh = last_row.get('MACDh_12_26_9')
            if macd is not None and macdh is not None:
                tf_indicators['MACD'] = "Bullish" if macd > 0 and macdh > 0 else "Bearish"
                if macd > 0 and macdh > 0: total_bullish += 1
                else: total_bearish += 1

            # EMA Cross
            ema_20 = last_row.get('EMA_20')
            ema_50 = last_row.get('EMA_50')
            if ema_20 is not None and ema_50 is not None:
                tf_indicators['EMA Cross (20/50)'] = "Bullish" if ema_20 > ema_50 else "Bearish"
                if ema_20 > ema_50: total_bullish += 1
                else: total_bearish += 1

            # Supertrend
            supertrend_dir = last_row.get('SUPERTd_7_3.0')
            if supertrend_dir is not None:
                tf_indicators['SuperTrend'] = "Bullish" if supertrend_dir == 1 else "Bearish"
                if supertrend_dir == 1: total_bullish += 1
                else: total_bearish += 1

            # Aroon
            aroon_up = last_row.get('AROONU_14')
            aroon_down = last_row.get('AROOND_14')
            if aroon_up is not None and aroon_down is not None:
                tf_indicators['Aroon'] = "Bullish" if aroon_up > aroon_down else "Bearish"
                if aroon_up > aroon_down: total_bullish += 1
                else: total_bearish += 1

            # Stochastic
            stoch_k = last_row.get('STOCHk_14_3_3')
            if stoch_k is not None:
                tf_indicators['Stochastic'] = f"{stoch_k:.2f}"
                if stoch_k > 80: total_bearish += 1
                elif stoch_k < 20: total_bullish += 1

            indicator_results[tf] = tf_indicators

            # Lakukan analisis hanya pada timeframe 1 jam untuk kesederhanaan
            if tf == '1h':
                df_50 = df.tail(50)
                analysis_results['support_resistance'] = identify_support_resistance(df_50)
                analysis_results['chart_pattern'] = identify_chart_patterns(df_50)
                analysis_results['order_block'] = identify_order_block(df)
                analysis_results['last_price'] = f"{df['close'].iloc[-1]:.4f}"

        # Hitung skor sinyal
        signal_score = total_bullish - total_bearish

        if abs(signal_score) > 3: # Threshold untuk sinyal kuat
            return {
                "pair": pair,
                "signal_score": signal_score,
                "decision": "BELI KUAT" if signal_score > 0 else "JUAL KUAT",
                "last_price": analysis_results.get('last_price', 'N/A'),
                "indicator_results": indicator_results,
                "analysis_results": analysis_results
            }
        return None
    except Exception as e:
        # print(f"Gagal menganalisa {pair}: {e}")
        return None

# --- Rute Flask ---

@app.route('/')
def index():
    """Menampilkan halaman utama"""
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze_market():
    """Endpoint untuk memulai analisis pasar"""
    global binance_client
    # Inisialisasi klien Binance saat endpoint ini dipanggil
    if binance_client is None:
        try:
            # Timeout ditambahkan untuk mencegah hang jika ada masalah jaringan
            binance_client = Client("", "", requests_params={"timeout": 10})
            binance_client.ping()
        except BinanceAPIException as e:
            if "restricted location" in str(e):
                return jsonify({"error": "Layanan Binance tidak tersedia dari lokasi server ini (dibatasi). Analisis tidak dapat dilanjutkan."}), 503
            return jsonify({"error": f"Gagal terhubung ke Binance: {e}"}), 500
        except Exception as e:
            return jsonify({"error": f"Terjadi galat tak terduga saat koneksi ke Binance: {e}"}), 500


    all_pairs = get_all_futures_pairs()
    if not all_pairs:
        return jsonify({"error": "Tidak dapat mengambil daftar pasangan dari Binance."}), 500

    strong_signals = []
    # Menggunakan ThreadPoolExecutor untuk mempercepat analisis
    with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
        future_to_pair = {executor.submit(analyze_pair, pair): pair for pair in all_pairs}
        for future in concurrent.futures.as_completed(future_to_pair):
            result = future.result()
            if result:
                strong_signals.append(result)

    # Urutkan sinyal berdasarkan skor absolut
    strong_signals.sort(key=lambda x: abs(x['signal_score']), reverse=True)

    return jsonify(strong_signals[:10]) # Ambil 10 teratas

@app.route('/generate_prompt', methods=['POST'])
def generate_prompt_route():
    """Membuat prompt untuk AI dan mendapatkan hasilnya"""
    data = request.json
    pair_data = data.get('pair_data')
    api_key = data.get('apiKey')

    if not pair_data or not api_key:
        return jsonify({"error": "Data pasangan atau API Key tidak lengkap."}), 400

    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel('gemini-pro')
    except Exception as e:
        return jsonify({"error": f"Gagal mengkonfigurasi Gemini: {e}"}), 500

    # --- Membuat Prompt yang Detail ---

    # Mengumpulkan data indikator menjadi string yang rapi
    indicator_text = ""
    for tf, indicators in pair_data.get('indicator_results', {}).items():
        indicator_text += f"\n### Timeframe {tf}:\n"
        for name, value in indicators.items():
            indicator_text += f"- {name}: {value}\n"

    # Data analisis
    analysis = pair_data.get('analysis_results', {})
    sr = analysis.get('support_resistance', {})

    prompt = f"""
Anda adalah seorang trader profesional dan analis pasar crypto yang sangat berpengalaman.
Respon percakapan ini dengan gaya seperti grup sinyal premium di Telegram: informatif, interaktif, jelas, dan profesional.

**ANALISIS SINYAL UNTUK PASANGAN BERIKUT:**

*   **Nama Pasangan:** {pair_data.get('pair', 'N/A')}
*   **Harga Terakhir:** {pair_data.get('last_price', 'N/A')} USDT
*   **Keputusan Awal Sistem:** {pair_data.get('decision', 'N/A')}

---
**DATA TEKNIKAL INTERNAL:**

**Hasil Analisis Indikator:**
{indicator_text}

**Hasil Analisis Struktur Pasar (Timeframe 1 Jam):**
*   **Support Teridentifikasi:** {sr.get('support', 'N/A')} USDT
*   **Resistance Teridentifikasi:** {sr.get('resistance', 'N/A')} USDT
*   **Pola Chart Teridentifikasi:** {analysis.get('chart_pattern', 'N/A')}
*   **Order Block Teridentifikasi:** {analysis.get('order_block', 'N/A')}

---
**TUGAS ANDA:**

1.  **Analisis Eksternal:** Lakukan pencarian informasi di internet mengenai sentimen pasar terkini, berita fundamental, atau event penting yang berkaitan dengan {pair_data.get('pair', 'N/A')}.
2.  **Keputusan Akhir:** Berdasarkan SEMUA data di atas (internal & eksternal), berikan keputusan akhir yang **TEGAS dan EKSPLISIT**: **BUY/LONG** atau **SELL/SHORT**.
3.  **Saran Entry:** Berikan saran area harga untuk membuka posisi (entry point).
4.  **Tingkat Keyakinan:** Berikan tingkat keyakinan Anda pada analisis ini dalam bentuk persentase (contoh: Keyakinan: 85%).
5.  **Manajemen Risiko:** Jika saya menggunakan modal sebesar Rp 3.000.000 (tiga juta rupiah), berikan saran untuk:
    *   **Stop Loss (Harga & Persentase)**
    *   **Take Profit (Minimal 2 target)**
    *   **Leverage yang disarankan**
6.  **Pesan Penutup:** Tampilkan pesan "signal analyzer ai by bobacheese" di akhir respon Anda.
"""

    try:
        response = model.generate_content(prompt)
        # Mengambil data candlestick untuk grafik
        chart_data = get_candle_data(pair_data.get('pair'), '15m', limit=100)

        return jsonify({
            "ai_response": response.text,
            "chart_data": chart_data.to_dict(orient='records') if chart_data is not None else []
        })
    except Exception as e:
        return jsonify({"error": f"Terjadi error saat menghubungi Gemini AI: {e}"}), 500

@app.route('/check_gemini_key', methods=['POST'])
def check_gemini_key():
    api_key = request.json.get('apiKey')
    if not api_key:
        return jsonify({"valid": False, "error": "API Key tidak boleh kosong."}), 400
    try:
        genai.configure(api_key=api_key)
        # Coba list model sebagai cara validasi sederhana
        genai.list_models()
        return jsonify({"valid": True})
    except Exception as e:
        return jsonify({"valid": False, "error": str(e)}), 401

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5001)
