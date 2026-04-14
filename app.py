from flask import Flask, jsonify, request
from flask_cors import CORS
import pandas as pd

app = Flask(__name__)
CORS(app)

def calc_ema(series, period):
    return series.ewm(span=period, adjust=False).mean()

def calc_macd(close):
    ema12 = calc_ema(close, 12)
    ema26 = calc_ema(close, 26)
    macd_line = ema12 - ema26
    signal_line = calc_ema(macd_line, 9)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram

def get_signal(symbol, source='VCI'):
    try:
        from vnstock import Quote
        q = Quote(symbol=symbol.upper(), source=source)
        df = q.history(length='60', interval='1D')

        if df is None or len(df) < 30:
            return {'error': f'Không đủ dữ liệu cho mã {symbol}'}

        close = df['close'].astype(float)
        ema20 = calc_ema(close, 20)
        _, _, hist = calc_macd(close)

        price_now  = close.iloc[-1]
        price_prev = close.iloc[-2]
        ema20_now  = ema20.iloc[-1]
        ema20_prev = ema20.iloc[-2]
        hist_now   = hist.iloc[-1]

        cross_up   = (price_now > ema20_now) and (price_prev <= ema20_prev)
        cross_down = (price_now < ema20_now) and (price_prev >= ema20_prev)

        if hist_now > 0 and cross_up:
            signal = 'MUA'
        elif hist_now < 0 and cross_down:
            signal = 'BÁN'
        else:
            signal = 'CHỜ'

        last_time = str(df['time'].iloc[-1])[:10]

        return {
            'symbol':       symbol.upper(),
            'signal':       signal,
            'price':        round(float(price_now), 2),
            'ema20':        round(float(ema20_now), 2),
            'macd_hist':    round(float(hist_now), 4),
            'price_vs_ema': 'trên' if price_now > ema20_now else 'dưới',
            'hist_sign':    'dương' if hist_now > 0 else 'âm',
            'cross_up':     bool(cross_up),
            'cross_down':   bool(cross_down),
            'last_session': last_time,
            'source':       source
        }

    except Exception as e:
        return {'error': str(e)}

@app.route('/signal')
def signal_endpoint():
    symbol = request.args.get('symbol', '').strip().upper()
    source = request.args.get('source', 'VCI')
    if not symbol:
        return jsonify({'error': 'Thiếu tham số symbol'}), 400
    if source not in ['VCI', 'KBS']:
        source = 'VCI'
    return jsonify(get_signal(symbol, source))

@app.route('/health')
def health():
    return jsonify({'status': 'ok', 'message': 'Stock Signal API đang chạy'})

@app.route('/')
def index():
    return jsonify({'service': 'Stock Signal API', 'endpoints': ['/health', '/signal?symbol=VNM']})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
