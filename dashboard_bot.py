//@version=6
indicator("Smart Reversal Pro V1", overlay=true, max_labels_count=500, max_boxes_count=100)
// ===== SETTINGS =====
rsiLength = input.int(14, "RSI Length")
swingLength = input.int(5, "Liquidity Swing Length")
volumeLength = input.int(20, "Volume Average")
atrLength = input.int(14, "ATR Length")
riskReward = input.float(2.0, "Risk Reward", minval=1)
// ===== INDICATORS =====
rsi = ta.rsi(close, rsiLength)
avgVolume = ta.sma(volume, volumeLength)
atr = ta.atr(atrLength)
// ===== SWING LEVELS =====
swingHigh = ta.pivothigh(high, swingLength, swingLength)
swingLow = ta.pivotlow(low, swingLength, swingLength)
lastHigh = ta.valuewhen(not na(swingHigh), swingHigh, 0)
lastLow = ta.valuewhen(not na(swingLow), swingLow, 0)
// ===== LIQUIDITY SWEEP =====
bullSweep = not na(lastLow) and low < lastLow and close > lastLow
bearSweep = not na(lastHigh) and high > lastHigh and close < lastHigh
// ===== RSI DIVERGENCE =====
priceLow = ta.pivotlow(low, 5, 5)
priceHigh = ta.pivothigh(high, 5, 5)
rsiLow = ta.pivotlow(rsi, 5, 5)
rsiHigh = ta.pivothigh(rsi, 5, 5)
bullDiv = not na(priceLow) and not na(rsiLow) and low[5] < low[10] and rsi[5] > rsi[10]
bearDiv = not na(priceHigh) and not na(rsiHigh) and high[5] > high[10] and rsi[5] < rsi[10]
// ===== CANDLE CONFIRMATION =====
bullCandle = close > open and close > high[1]
bearCandle = close < open and close < low[1]
// ===== VOLUME =====
volumeOK = volume > avgVolume
// ===== EARLY SIGNALS =====
earlyBuy = bullSweep or bullDiv
earlySell = bearSweep or bearDiv
// ===== CONFIRMED SIGNALS =====
buySignal = earlyBuy and bullCandle and volumeOK and barstate.isconfirmed
sellSignal = earlySell and bearCandle and volumeOK and barstate.isconfirmed
// ===== ENTRY / SL / TP =====
buyEntry = close
buySL = close - atr
buyTP = close + (atr * riskReward)
sellEntry = close
sellSL = close + atr
sellTP = close - (atr * riskReward)
// ===== DISPLAY =====
plotshape(earlyBuy and not buySignal, title="Early Buy", style=shape.circle, location=location.belowbar, color=color.yellow, size=size.tiny, text="EARLY")
plotshape(earlySell and not sellSignal, title="Early Sell", style=shape.circle, location=location.abovebar, color=color.orange, size=size.tiny, text="EARLY")
plotshape(buySignal, title="BUY", style=shape.labelup, location=location.belowbar, color=color.green, text="BUY", textcolor=color.white)
plotshape(sellSignal, title="SELL", style=shape.labeldown, location=location.abovebar, color=color.red, text="SELL", textcolor=color.white)
// ===== TRADE LEVELS =====
if buySignal
    line.new(bar_index, buySL, bar_index + 10, buySL, color=color.red, style=line.style_dashed)
    line.new(bar_index, buyTP, bar_index + 10, buyTP, color=color.green, style=line.style_dashed)
    label.new(bar_index, low, "BUY\nEntry: " + str.tostring(buyEntry, format.mintick) + "\nSL: " + str.tostring(buySL, format.mintick) + "\nTP: " + str.tostring(buyTP, format.mintick), style=label.style_label_up, color=color.green, textcolor=color.white)
if sellSignal
    line.new(bar_index, sellSL, bar_index + 10, sellSL, color=color.red, style=line.style_dashed)
    line.new(bar_index, sellTP, bar_index + 10, sellTP, color=color.green, style=line.style_dashed)
    label.new(bar_index, high, "SELL\nEntry: " + str.tostring(sellEntry, format.mintick) + "\nSL: " + str.tostring(sellSL, format.mintick) + "\nTP: " + str.tostring(sellTP, format.mintick), style=label.style_label_down, color=color.red, textcolor=color.white)
// ===== ALERTS =====
alertcondition(earlyBuy, "Early BUY", "Possible bullish reversal")
alertcondition(earlySell, "Early SELL", "Possible bearish reversal")
alertcondition(buySignal, "Confirmed BUY", "Confirmed bullish reversal")
alertcondition(sellSignal, "Confirmed SELL", "Confirmed bearish reversal")
