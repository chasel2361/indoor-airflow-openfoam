<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>V3.1｜客餐廚風口配置</title>
<style>
body{margin:0;background:#edf1f3;color:#19374a;font:16px/1.6 system-ui}
main{margin:4vh auto;padding:0 4%;max-width:1080px;display:grid;grid-template-columns:1fr 2fr;gap:24px}
aside{padding-top:3vh}h1{font-size:26px;margin:4px 0 24px}small{color:#507181}
label{cursor:pointer;display:block;padding:12px;border:2px solid transparent;background:white;border-radius:10px;margin:9px 0}
label:has(:checked){border-color:#1455cf;color:#1455cf}
svg{width:100%;background:white;border-radius:16px}
text{font:bold 11px system-ui;paint-order:stroke;stroke:white;stroke-width:3px;text-anchor:middle}
.caseB2,main:has(#b:checked) .caseA{display:none}main:has(#b:checked) .caseB2{display:inline}
main:has(#structure:not(:checked)) .structure{display:none}
@media(max-width:760px){main{display:block;margin:0}aside{padding-top:10px}}
</style>
<main><aside><small>V3.1　／　吊隱式冷氣</small><h1>客餐廚風口配置</h1>
<label><input type="radio" name="case" checked> A　餐廳側往陽台</label>
<label><input type="radio" name="case" id="b"> B2　沿電視牆繞至陽台側</label>
<label><input type="checkbox" id="structure" checked> 橘色梁與天花分區虛線</label>
<p><b style="color:#1455cf">藍色　送風口與預計方向</b><br><b style="color:#843cc0">紫色　回風口</b><br>深灰　主機預留空間<br>藍綠　客廳送風管暫定路徑</p>
<p>僅比較客廳送風管的平面長度。廚房送風及餐廳回風位置固定，未繪製其管線。</p>
<small>圖中箭頭只表示水平導風方向。機身、風口尺寸暫估，尚未模擬風速與溫度。</small></aside>
<svg viewBox="10 10 640 380" role="img" aria-label="客餐廚兩個送風方向方案">
<image width="650" height="700" href="data:image/png;base64,BACKGROUND"/>
LAYERS</svg></main></html>
