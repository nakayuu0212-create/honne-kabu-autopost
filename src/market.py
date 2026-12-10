"""NY市場・先物・為替の終値を取得する（yfinance）。

数字は必ずここで取ったものだけを画像に載せる。AIには数字を作らせない。
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, asdict
from zoneinfo import ZoneInfo

import jpholiday
import yfinance as yf

ET = ZoneInfo("America/New_York")
JST = ZoneInfo("Asia/Tokyo")

# (ティッカー, 表示名, 単位, 小数桁)
INDICES = [
    ("^DJI", "NYダウ", "", 0),
    ("^GSPC", "S&P500", "", 0),
    ("^IXIC", "ナスダック", "", 0),
    ("^SOX", "SOX指数", "", 0),
    ("^VIX", "VIX恐怖指数", "", 2),
    ("^TNX", "米10年金利", "%", 3),
    ("JPY=X", "ドル円", "円", 2),
    ("CL=F", "WTI原油", "$", 2),
    ("GC=F", "金先物", "$", 0),
    ("BTC-USD", "ビットコイン", "$", 0),
]
STOCKS = [
    ("NVDA", "エヌビディア"),
    ("AAPL", "アップル"),
    ("MSFT", "マイクロソフト"),
    ("AMZN", "アマゾン"),
    ("GOOGL", "アルファベット"),
    ("META", "メタ"),
    ("TSLA", "テスラ"),
]
NIKKEI_FUT = "NIY=F"  # CME日経平均先物（円建て）
NIKKEI = "^N225"


@dataclass
class Quote:
    symbol: str
    name: str
    close: float
    prev: float
    unit: str = ""
    digits: int = 0

    @property
    def change(self) -> float:
        return self.close - self.prev

    @property
    def pct(self) -> float:
        return (self.close / self.prev - 1) * 100 if self.prev else 0.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d.update(change=round(self.change, 4), pct=round(self.pct, 2))
        return d


def _last_two(symbol: str):
    hist = yf.Ticker(symbol).history(period="10d", interval="1d", auto_adjust=False)
    hist = hist.dropna(subset=["Close"])
    if len(hist) < 2:
        raise RuntimeError(f"{symbol}: データ不足")
    return hist.index[-1].date(), float(hist["Close"].iloc[-1]), float(hist["Close"].iloc[-2])


def next_tse_day(today_jst: dt.date) -> dt.date:
    """当日を含めて次の東証営業日（年末年始12/31〜1/3も休場）。"""
    d = today_jst
    while d.weekday() >= 5 or jpholiday.is_holiday(d) or (d.month, d.day) in {(12, 31), (1, 1), (1, 2), (1, 3)}:
        d += dt.timedelta(days=1)
    return d


def fetch(now: dt.datetime | None = None, require_fresh: bool = True) -> dict:
    now = now or dt.datetime.now(tz=JST)
    us_date, _, _ = _last_two("^GSPC")
    expected = now.astimezone(ET).date()
    # 日本時間の早朝に動かすので、ETの「今日」＝直近の米国営業日のはず
    if require_fresh and us_date != expected:
        return {"skip": True, "reason": f"米国市場の最新日が{us_date}（期待値{expected}）。米国休場の可能性"}

    indices = []
    for sym, name, unit, digits in INDICES:
        _, c, p = _last_two(sym)
        indices.append(Quote(sym, name, c, p, unit, digits))

    stocks = []
    for sym, name in STOCKS:
        _, c, p = _last_two(sym)
        stocks.append(Quote(sym, name, c, p, "$", 2))
    stocks.sort(key=lambda q: q.pct, reverse=True)

    _, fut, _ = _last_two(NIKKEI_FUT)
    n_date, n_close, _ = _last_two(NIKKEI)
    jp_day = next_tse_day(now.astimezone(JST).date())

    return {
        "skip": False,
        "us_date": us_date.isoformat(),
        "jp_session": jp_day.isoformat(),
        "indices": [q.to_dict() for q in indices],
        "stocks": [q.to_dict() for q in stocks],
        "nikkei": {
            "close": round(n_close, 2),
            "close_date": n_date.isoformat(),
            "futures": round(fut, 0),
            "gap": round(fut - n_close, 0),
            "gap_pct": round((fut / n_close - 1) * 100, 2),
        },
    }


if __name__ == "__main__":
    import json, sys

    print(json.dumps(fetch(require_fresh="--any" not in sys.argv), ensure_ascii=False, indent=2))
