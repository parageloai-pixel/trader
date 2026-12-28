"""PDF '47인 투자자 정리' 기법 -> Pine v6 지표 생성기.  python3 tools/build_masters.py"""
import pathlib
OUT = pathlib.Path(__file__).resolve().parent.parent / "pine" / "masters"

# 필요한 공통 계산만 골라 넣는다
P = {
"vol":  "v20 = ta.sma(volume, 20)[1]",
"idx":  '''useIdx = input.bool(true, "지수 필터 (지수>50일선 + 50·200일선 우상향)")
idxSym = input.symbol("KRX:KOSPI", "지수 (미국주식이면 TVC:SPX 등으로 변경)")
idxF() =>
    a = ta.sma(close, 50)
    b = ta.sma(close, 200)
    (close > a and a > a[5] and b > b[5])[1]
idxRaw = request.security(idxSym, "D", idxF(), lookahead = barmerge.lookahead_on)
idxOK = not useIdx or idxRaw''',
"big":  "bodyA = ta.sma(math.abs(close - open), 20)[1]\nbig = close > open and close - open > 1.5 * bodyA",
"hh":   "hh120 = ta.highest(high, 120)[1]\nhhAge = -ta.highestbars(high, 120)[1] + 1",
"nh":   "nh = close > hh120 and big and volume > v20 * 2\nnhAge = nz(ta.barssince(nh), 999)\nnhVol = ta.valuewhen(nh, volume, 0)",
"ma":   "ma20 = ta.sma(close, 20)\nma50 = ta.sma(close, 50)\nma60 = ta.sma(close, 60)\nma120 = ta.sma(close, 120)",
"ath":  '''ma100 = ta.sma(close, 100)
var float ath = 0.0
var int athB = 0
var float loS = na
var float mrS = na
athP = ath
athAge = bar_index - athB
loP = loS
mrP = mrS
if high > ath
    ath := high
    athB := bar_index
    loS := low
    mrS := close / ma100
else
    loS := math.min(loS, low)
    mrS := math.min(mrS, close / ma100)''',
"pv":   '''pl = ta.pivotlow(low, 5, 5)
hiBetween(int a, int b) =>
    float m = na
    for i = a to b
        m := na(m) ? high[i] : math.max(m, high[i])
    m''',
}
ORDER = ["vol","idx","big","hh","nh","ma","ath","pv"]

ENGINE = '''// ── 매매 엔진: 신호봉 종가 매수, 왕복비용 차감, 손절 우선(보수적), 미청산은 현재가로 평가 ──
cost = input.float(0.3, "왕복 비용 % (수수료+세금)")
y0 = input.int(1990, "검증 시작 연도")
y1 = input.int(2100, "검증 종료 연도")
sim(bool sig, float stp, float lv, float tp1, float tpx, bool ex, bool np, int mb) =>
    var int pos = 0
    var float ep = na
    var float st = na
    var float el = na
    var float tx = na
    var int eb = 0
    var bool hf = false
    var float acc = 0.0
    var int n = 0
    var int w = 0
    var float gp = 0.0
    var float gl = 0.0
    var float mae = 0.0
    int ev = 0
    float r = na
    if pos == 1
        float px = na
        if open <= st
            px := open
        else if low <= st
            px := st
        else
            if tp1 > 0 and not hf and high >= ep * (1 + tp1 / 100)
                hf := true
                acc := tp1 / 2
                ev := 2
            if high >= tx
                px := math.max(open, tx)
            else if close < el or (ex and (not np or close > ep * (1 + cost / 100))) or (mb > 0 and bar_index - eb >= mb)
                px := close
        mae := math.min(mae, (math.max(low, nz(math.min(st, open), low)) / ep - 1) * 100)
        if not na(px)
            r := (px / ep - 1) * 100 * (hf ? 0.5 : 1) + acc - cost
            n += 1
            w += r > 0 ? 1 : 0
            gp += math.max(r, 0)
            gl += math.max(-r, 0)
            pos := 0
            ev := 3
    else if sig and barstate.isconfirmed and year >= y0 and year <= y1
        pos := 1
        ep := close
        st := stp
        el := lv
        tx := tpx
        eb := bar_index
        hf := false
        acc := 0.0
        ev := 1
    float o = pos == 1 ? (close / ep - 1) * 100 * (hf ? 0.5 : 1) + acc - cost : 0.0
    [ev, r, ep, st, pos, n + pos, w + (o > 0 ? 1 : 0), gp + math.max(o, 0), gl + math.max(-o, 0), mae]
'''

# id, 파일명, 이름, 출처, 필요 공통부, 설명, 함수본문(마지막 줄: [sig, stop, lvl, tp1, tpx, exit, needProfit, maxBars])
T = [
("01","box_breakout","장기 박스권 돌파","듀크·전황·육과장",["vol","idx","ma"],
 "반년(120봉) 횡보 박스 상단을 거래량 2배 양봉으로 돌파 → 종가 매수. 돌파선 -3% 훼손/10% 손절, 20% 절반 익절, 60일선 이탈 청산",
'''    top = ta.highest(high, 120)[1]
    bot = ta.lowest(low, 120)[1]
    sig = idxOK and top / bot <= 1.4 and close > top and close > open and volume > v20 * 2
    [sig, close * 0.9, top * 0.97, 20.0, float(na), close < ma60, false, 0]'''),
("02","ath_breakout","역사적 신고가 돌파","윌리엄 오닐 류",["vol","idx","ma","ath"],
 "5주(25봉) 이상 쉬었던 역사적 고점을 거래량 1.5배 양봉으로 돌파 → 종가 매수. 10% 손절, 20% 절반 익절, 50일선 이탈 청산",
'''    sig = idxOK and bar_index > 250 and athAge >= 25 and close > athP and close > open and volume > v20 * 1.5
    [sig, close * 0.9, float(na), 20.0, float(na), close < ma50, false, 0]'''),
("03","breakout_retest","돌파 후 되돌림","추세추종 타점 2번",["vol","idx","hh","ma"],
 "120봉 고점을 거래량 1.5배로 돌파한 뒤 3~30봉 안에 돌파선까지 눌렸다가 반등하는 양봉 매수. 돌파선 -3% 훼손 시 손절",
'''    var float L = na
    var int B = 0
    if close < L * 0.97 or bar_index - B > 30
        L := na
    age = bar_index - B
    sig = idxOK and age >= 3 and low <= L * 1.02 and close > L and close > open and close > close[1]
    lv = L
    if sig
        L := na
    if close > hh120 and close > open and volume > v20 * 1.5
        L := hh120
        B := bar_index
    [sig, close * 0.9, lv * 0.97, 20.0, float(na), close < ma60, false, 0]'''),
("04","ma_pullback","이평선 눌림목","남석관(10~20일)·올투(50~60일)",["vol","idx","hh","ma"],
 "20>60>120일 정배열 + 최근 40봉 안에 신고가 → 20일선까지 눌린 뒤 전일 고가를 넘는 양봉 매수. 10% 손절, 60일선 이탈 청산",
'''    rec = ta.barssince(close > hh120)
    touch = ta.lowest(low, 3) <= ma20 * 1.01
    sig = idxOK and nz(rec, 999) <= 40 and ma20 > ma60 and ma60 > ma120 and ma60 > ma60[5] and touch and close > ma20 and close > open and close > high[1]
    [sig, close * 0.9, float(na), 20.0, float(na), close < ma60, false, 0]'''),
("05","ocean_55_20","55일 신고가 / 20일 신저가","오션드라이브",[],
 "55일 신고가 종가 매수, 20일 신저가 매도, 손절 2ATR",
'''    h55 = ta.highest(high, 55)[1]
    l20 = ta.lowest(low, 20)[1]
    a = ta.atr(20)
    [close > h55, close - 2 * a, float(na), 0.0, float(na), close < l20, false, 0]'''),
("06","vcp_base","변동성 축소 베이스 (컵·깃발)","윌리엄 오닐 류·김형준",["vol","idx","ma"],
 "12~40% 조정 베이스 + 거래량 감소 + 50일선 근처 버팀 + 최근 10봉 폭이 베이스의 절반 이하로 축소 → 10봉 고점을 거래량 1.5배로 돌파 시 매수",
'''    bh = ta.highest(high, 60)[1]
    bl = ta.lowest(low, 60)[1]
    hi10 = ta.highest(high, 10)[1]
    l10 = ta.lowest(low, 10)[1]
    dry = ta.sma(volume, 10)[1] < ta.sma(volume, 50)[1]
    dep = 1 - bl / bh
    sig = idxOK and dep >= 0.12 and dep <= 0.40 and dry and (hi10 - l10) <= 0.5 * (bh - bl) and l10 >= ma50 * 0.95 and close > hi10 and close > ma50 and close > open and volume > v20 * 1.5
    [sig, close * 0.9, float(na), 20.0, float(na), close < ma50, false, 0]'''),
("07","double_bottom_w","이중바닥 W 돌파","차트 패턴편",["vol","ma","pv"],
 "하락 후 3% 이내로 비슷한 저점 2개 + 목선 5% 이상 → 목선을 평균 이상 거래량으로 종가 돌파 시 매수. 두 번째 저점(최대 10%) 손절",
'''    var float p1 = na
    var int q1 = 0
    var float nk = na
    var float lo = na
    var int wb = 0
    h120 = ta.highest(high, 120)
    if not na(pl)
        gap = bar_index - 5 - q1
        if not na(p1) and gap >= 10 and gap <= 60 and math.abs(pl / p1 - 1) <= 0.03
            m = hiBetween(5, 5 + gap)
            if m >= math.max(pl, p1) * 1.05 and h120 >= m * 1.1
                nk := m
                lo := pl
                wb := bar_index
        p1 := pl
        q1 := bar_index - 5
    if close < lo or bar_index - wb > 40
        nk := na
    sig = close > nk and close > open and volume > v20
    s = math.max(lo, close * 0.9)
    if sig
        nk := na
    [sig, s, float(na), 20.0, float(na), close < ma60 and close[1] >= ma60[1], false, 0]'''),
("08","inverse_head_shoulders","역헤드앤숄더 돌파","차트 패턴편",["vol","ma","pv"],
 "왼어깨-머리-오른어깨 저점 3개(머리가 3% 이상 낮고 어깨차 8% 이내) → 목선을 평균 이상 거래량으로 돌파 시 매수. 오른쪽 어깨 저점(최대 10%) 손절",
'''    var float p0 = na
    var float p1 = na
    var int b0 = 0
    var int q1 = 0
    var float nk = na
    var float lo = na
    var int wb = 0
    if not na(pl)
        gap = bar_index - 5 - b0
        if not na(p0) and gap >= 20 and gap <= 120 and p1 < p0 * 0.97 and p1 < pl * 0.97 and math.abs(pl / p0 - 1) <= 0.08
            nk := hiBetween(5, 5 + gap)
            lo := pl
            wb := bar_index
        p0 := p1
        b0 := q1
        p1 := pl
        q1 := bar_index - 5
    if close < lo or bar_index - wb > 40
        nk := na
    sig = close > nk and close > open and volume > v20
    s = math.max(lo, close * 0.9)
    if sig
        nk := na
    [sig, s, float(na), 20.0, float(na), close < ma60 and close[1] >= ma60[1], false, 0]'''),
("09","growth_second_leg","성장주 2차 분출","30년 노하우 성장주 차트",["idx","ath"],
 "역사적 신고가 이후 조정이 30% 이내이고 100일선 근처를 지지(-10% 허용)하며 5주~1년(25~250봉) 안에 신고가를 다시 돌파할 때 매수. 100일선 이탈 청산",
'''    sig = idxOK and bar_index > 250 and athAge >= 25 and athAge <= 250 and loP >= athP * 0.7 and mrP >= 0.9 and close > athP and close > open
    [sig, close * 0.9, float(na), 20.0, float(na), close < ma100, false, 0]'''),
("10","newhigh_doji","신고가 후 거래량 감소 도지","김형준",["vol","idx","big","hh","nh"],
 "거래량 2배 장대양봉으로 120봉 신고가 → 5봉 안에 거래량이 절반 이하로 줄어든 도지가 5일선 위에서 나오면 매수. 5일선 이탈/3% 손절",
'''    sm5 = ta.sma(close, 5)
    doji = math.abs(close - open) <= 0.3 * (high - low)
    sig = idxOK and nhAge >= 1 and nhAge <= 5 and doji and volume < nhVol * 0.5 and close > sm5
    [sig, close * 0.97, float(na), 0.0, float(na), close < sm5, false, 0]'''),
("11","closing_bet","신고가 근접 종가베팅","침착해·신정재·김명운",["vol","idx","big","hh"],
 "120봉 고점 이후 10~80봉 기간조정 → 고점 -7%~+3% 구간에서 거래량 2배 장대양봉이면 종가 매수. 2% 익절, 3% 손절, 최대 3일",
'''    sig = idxOK and hhAge >= 10 and hhAge <= 80 and close >= hh120 * 0.93 and close <= hh120 * 1.03 and big and volume > v20 * 2
    [sig, close * 0.97, float(na), 0.0, close * 1.02, false, false, 3]'''),
("12","ma8_pullback","신고가 장대양봉 후 8일선 눌림","유목민",["vol","idx","big","hh","nh"],
 "거래량 2배 신고가 장대양봉 후 2~10봉 안에 8일선까지 눌렸다가 지지하는 양봉 매수. 10% 익절(김명운), 3% 손절, 8일선 -2% 이탈 청산",
'''    sm8 = ta.sma(close, 8)
    sig = idxOK and nhAge >= 2 and nhAge <= 10 and low <= sm8 * 1.01 and close > sm8 and close > open
    [sig, close * 0.97, float(na), 0.0, close * 1.1, close < sm8 * 0.98, false, 15]'''),
("13","oversold_reversal","과매도 역추세","김종봉·굿트레이더·후지모토 등",[],
 "볼린저밴드(20,2) 하단 이탈 + 엔벨로프(20,10%) 하단 이탈 + RSI 30 이하 → 매수, 20일선 회복 + 수익일 때만 매도. 원문대로 손절 없음(기본)",
'''    m = ta.sma(close, 20)
    d = ta.stdev(close, 20)
    r = ta.rsi(close, 14)
    sig = close < m - 2 * d and close < m * 0.9 and r <= 30
    [sig, stopPct > 0 ? close * (1 - stopPct / 100) : float(na), float(na), 0.0, float(na), close >= m, stopPct == 0, 0]'''),
("14","half_retrace","50% 조정 규칙","지지와 저항편",[],
 "30% 이상 상승 후 상승폭의 45~67%를 되돌린 자리에서 전일 고가를 넘는 양봉 매수. 2/3 되돌림 이탈 손절, 전고점 익절",
'''    hh = ta.highest(high, 120)
    hb = nz(-ta.highestbars(high, 120), 1)
    l120 = ta.lowest(low, 120)
    ll = l120[math.min(hb, 119)]
    mn = ta.lowest(low, math.max(hb, 1))
    rg = hh - ll
    sig = bar_index > 260 and hb >= 5 and hb <= 60 and hh / ll >= 1.3 and mn <= hh - 0.45 * rg and mn >= hh - 0.667 * rg and close > open and close > high[1] and close < hh - 0.33 * rg
    [sig, hh - 0.667 * rg, float(na), 0.0, hh, false, false, 0]'''),
("15","line_saucer","선형·접시형 바닥 돌파","차트 패턴편",["vol","ma"],
 "고점 대비 20% 이상 하락 후 (선형) 40봉 폭 15% 이내 횡보 상단을 거래량 2배로 돌파, 또는 (접시형) 둥근 바닥 + 거래량 증가 + 10봉 플랫폼 돌파 시 매수",
'''    top = ta.highest(high, 40)[1]
    bot = ta.lowest(low, 40)[1]
    h250 = ta.highest(high, 250)
    hi10 = ta.highest(high, 10)[1]
    l10 = ta.lowest(low, 10)[1]
    vA = ta.sma(volume, 20)
    ln = top / bot <= 1.15 and close > top and volume > v20 * 2
    sc = ma20[40] > ma20[20] * 1.03 and ma20 > ma20[20] * 1.03 and vA > vA[20] and hi10 / l10 <= 1.12 and close > hi10 and volume > v20 * 1.5
    sig = h250 >= close * 1.2 and close > open and (ln or sc)
    [sig, close * 0.9, float(na), 20.0, float(na), close < ma60, false, 0]'''),
("16","monthly_5ma","월봉 5선 3개월 안착","육과장",[],
 "월봉 종가가 5개월선 위에서 3개월 연속 마감하면 다음 달 첫날 매수, 월봉이 5개월선 아래로 마감하면 매도. 10% 손절 (일봉 차트에서 사용)",
'''    mF() => 0
'''),
]
M16_PRE = '''mF() =>
    ab = close > ta.sma(close, 5)
    c = ab and ab[1] and ab[2] and not ab[3]
    [c[1], not ab[1]]
[mUp3, mDn] = request.security(syminfo.tickerid, "M", mF(), lookahead = barmerge.lookahead_on)
newM = ta.change(time("M")) != 0'''
M16 = "    [mUp3 and newM, close * 0.9, float(na), 0.0, float(na), mDn, false, 0]"
P["m16"] = M16_PRE; ORDER.append("m16")
P["stop"] = 'stopPct = input.float(0, "과매도 역추세 손절 % (0 = 원문대로 손절 없음)")'; ORDER.append("stop")
T = [list(t) for t in T]
T[15][4] = ["m16"]; T[15][6] = M16
T[12][4] = ["stop"]

def pre(keys): return "\n".join(P[k] for k in ORDER if k in keys)

TAIL = '''[sg, sS, sL, sH, sT, sX, sP, sM] = tech()
[ev, r, ep, st, pos, n, w, gp, gl, mae] = sim(sg, sS, sL, sH, sT, sX, sP, sM)
if ev == 1
    label.new(bar_index, low, "BUY\\n" + str.tostring(ep, format.mintick) + (na(st) ? "" : "\\n손절 " + str.tostring(st, format.mintick)), yloc = yloc.belowbar, style = label.style_label_up, color = color.green, textcolor = color.white, size = size.small)
if ev == 3
    label.new(bar_index, high, "SELL\\n" + str.tostring(r, "+0.0;-0.0") + "%", yloc = yloc.abovebar, style = label.style_label_down, color = r > 0 ? color.blue : color.red, textcolor = color.white, size = size.small)
plotshape(ev == 2, "1차 익절", shape.circle, location.abovebar, color.orange, text = "절반익절", textcolor = color.orange)
plot(pos == 1 ? ep : na, "진입가", color.gray, 1, plot.style_linebr)
plot(pos == 1 ? st : na, "손절가", color.red, 2, plot.style_linebr)
var tb = table.new(position.top_right, 2, 6, color.new(color.black, 20), border_width = 1)
row(int i, string a, string b) =>
    table.cell(tb, 0, i, a, text_color = color.white, text_halign = text.align_left)
    table.cell(tb, 1, i, b, text_color = color.yellow)
if barstate.islast
    row(0, "이 종목 성적", str.tostring(n) + "회")
    row(1, "승률", n > 0 ? str.tostring(100.0 * w / n, "0.0") + "%" : "-")
    row(2, "손익비(PF)", gl > 0 ? str.tostring(gp / gl, "0.00") : "-")
    row(3, "평균 손익/회", n > 0 ? str.tostring((gp - gl) / n, "0.00") + "%" : "-")
    row(4, "보유 중 최대 평가손", str.tostring(mae, "0.0") + "%")
    row(5, "현재", pos == 1 ? "보유중" : "대기")
plot(n, "거래수", display = display.data_window)
plot(w, "승리수", display = display.data_window)
plot(gp, "총이익%", display = display.data_window)
plot(gl, "총손실%", display = display.data_window)
alertcondition(ev == 1, "매수 신호", "{{ticker}} 매수 신호 @ {{close}}")
alertcondition(ev == 2, "1차 익절", "{{ticker}} 1차 익절 구간")
alertcondition(ev == 3, "청산 신호", "{{ticker}} 청산 @ {{close}}")
'''
for i, f, name, who, need, desc, body in T:
    s = f'//@version=6\n// [{i}] {name} — {who}\n// {desc}\n// 일봉 전용. 재료·수급·업종은 차트로 판별 불가하므로 직접 확인할 것.\n'
    s += f'indicator("거장{i} {name} ({who})", "거장{i}", overlay = true, max_labels_count = 500, max_bars_back = 500)\n'
    s += (pre(need) + "\n" if need else "") + "tech() =>\n" + body + "\n" + ENGINE + TAIL
    (OUT / f"{i}_{f}.pine").write_text(s, encoding="utf-8")

b = '//@version=6\n// 거장 16기법 성적표: 지금 보는 종목에서 각 기법의 승률·PF를 한 표로 비교 (일봉 전용)\n'
b += 'indicator("거장00 16기법 성적표", "거장00", overlay = true, max_bars_back = 500)\n'
b += pre([k for k in ORDER]) + "\n" + ENGINE
b += '''pk(int n, int w, float a, float b) => n * 1e11 + w * 1e8 + math.round(a) * 1e4 + math.round(b)
var tb = table.new(position.top_right, 6, 18, color.new(color.black, 15), border_width = 1)
cell(int c, int r, string t, color k) => table.cell(tb, c, r, t, text_color = k, text_size = size.small)
if barstate.islast
    cell(0, 0, "기법", color.white)
    cell(1, 0, "거래", color.white)
    cell(2, 0, "승률", color.white)
    cell(3, 0, "PF", color.white)
    cell(4, 0, "평균%", color.white)
    cell(5, 0, "최대평가손%", color.white)
rowf(int i, string nm, int n, int w, float gp, float gl, float mae, int pos) =>
    if barstate.islast
        k = n == 0 ? color.gray : gp > gl ? color.lime : color.red
        cell(0, i, nm + (pos == 1 ? " ●보유" : ""), color.white)
        cell(1, i, str.tostring(n), k)
        cell(2, i, n > 0 ? str.tostring(100.0 * w / n, "0") + "%" : "-", k)
        cell(3, i, gl > 0 ? str.tostring(gp / gl, "0.00") : "-", k)
        cell(4, i, n > 0 ? str.tostring((gp - gl) / n, "0.0") : "-", k)
        cell(5, i, str.tostring(mae, "0"), k)
'''
for i, f, name, who, need, desc, body in T:
    k = int(i)
    b += f'''t{i}() =>
{body}
[a{k}, b{k}, c{k}, d{k}, e{k}, f{k}, g{k}, h{k}] = t{i}()
[ev{k}, r{k}, ep{k}, st{k}, ps{k}, n{k}, w{k}, gp{k}, gl{k}, m{k}] = sim(a{k}, b{k}, c{k}, d{k}, e{k}, f{k}, g{k}, h{k})
rowf({k}, "{i} {name}", n{k}, w{k}, gp{k}, gl{k}, m{k}, ps{k})
plot(pk(n{k}, w{k}, gp{k}, gl{k}), "{i}", display = display.none)
'''
b += 'plot(m13, "13mae", display = display.none)\n'
(OUT / "00_scorecard.pine").write_text(b, encoding="utf-8")
print("ok", len(T))
