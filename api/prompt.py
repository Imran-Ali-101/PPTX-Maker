import json
from http.server import BaseHTTPRequestHandler

BASE_PROMPT = r"""You are generating input for my "PPTX Maker" web tool. The tool reads one HTML file and converts every slide into a real, animated .pptx. Follow the format below EXACTLY, because the converter only understands this format. Output ONLY the HTML in one code block, then a short table (see OUTPUT).

=== HOW THE CONVERTER WORKS ===
- Each slide is rendered in a browser at 1280x720 px. The tool reads every element that has a data-type attribute: its position/size (getBoundingClientRect), text, font, color, and converts it.
- data-type="text"  -> becomes a NATIVE, editable PowerPoint text box.
- data-type="eq"    -> LaTeX equation ($$...$$), rendered by MathJax, inserted as a transparent PNG picture.
- data-type="img"   -> ANY visual (SVG, gradient, clip-path shape, lamp, icon, decoration). It is captured with a transparent background and inserted as a picture.
- A <div data-bg> (one per slide, full-size, with background color) sets the slide background color. Only a flat background-color is read (no gradients on data-bg; put gradients inside an img element).
- Slides are separated by the comment <!-- slide -->.
- All <style> blocks from the whole file are merged and shared by all slides: define CSS ONCE at the top, use unique class names, and do not repeat them per slide.
- Z-order = DOM order (later elements are on top).

=== ELEMENT RULES ===
1. Every element: position:absolute with px values (left/top/width/height). Slide canvas is 1280x720. No flex/grid for placing tracked elements, no % sizes, no vw/vh.
2. Text elements (data-type="text"):
   - ONE paragraph, ONE style per element. No <br>, no <span> with different colors/sizes, no bullet lists inside one element. For multiple lines/paragraphs/bullets, make separate text elements.
   - Always set explicitly: font-family, font-size (px), font-weight, color (rgb or hex), text-align (left, center or right only), width. Use Arial for English. For Bangla use "Nirmala UI".
   - No rotate/skew/scale transforms on text elements.
3. Image elements (data-type="img"): use inline <svg> (with viewBox) or a div with CSS. NO external URLs, NO remote images or fonts. Bitmap images only as base64 data URIs. Keep one logical visual per element (e.g. lamp = one element, light beam = another) so each can animate separately.
4. Equations: <div data-type="eq" ...>$$ LaTeX $$</div>
5. No CSS animations and no JavaScript. All animation is declared with the attributes below.

=== ANIMATION ATTRIBUTES (only these two in HTML) ===
- data-order="N"  : integer >= 1. The step in which the element appears. Elements with the same order or consecutive orders are later grouped by me in the tool's settings. If data-order is missing, the element is visible from the start of the slide.
- data-anim="fade" or "appear". Use only these two. (Default fade.)
Click/with-previous/after-previous, duration, delay and slide transitions are set by me in the tool's settings, NOT in HTML. Do not invent other attributes.

=== SLIDE EXAMPLE ===
<style>
 .a{position:absolute}
 .t{font-family:Arial,sans-serif;text-align:center;color:#2a303b}
</style>
<div data-bg class="a" style="inset:0;background:#2a303b"></div>
<div class="a t" data-type="text" style="left:80px;top:45px;width:900px;font-size:56px;font-weight:700;color:#fff;text-align:left">Title</div>
<svg class="a" data-type="img" data-order="1" data-anim="fade" viewBox="0 0 1280 720" style="left:0;top:0;width:1280px;height:720px">...</svg>
<div class="a t" data-type="text" data-order="2" data-anim="fade" style="left:596px;top:512px;width:380px;font-size:44px;font-weight:700">Your Idea</div>
<!-- slide -->
(next slide)

=== USING A REFERENCE .pptx (if attached) ===
1. Inspect it with python-pptx / unzip: for every slide read shapes (type, position, size, text, font, size, bold, color, fill, picture), the slide background, the <p:transition> and the <p:timing> animation tree (presetID, nodeType, order, duration, delay).
2. Convert units: 1 inch = 96 px, so px = EMU / 9525. The slide is 13.333in x 7.5in = 1280x720 px. If the reference has a different slide size, scale proportionally to 1280x720.
3. Rebuild every slide in the format above: text shapes -> data-type="text"; autoshapes, freeforms, icons, gradients, pictures -> inline SVG/CSS with data-type="img" (embed real bitmaps as base64 data URIs).
4. Map animations: presetID 10 (Fade) -> fade; presetID 1 (Appear) -> appear; anything else -> fade, and tell me which ones you downgraded. Keep the same appearance order via data-order.
5. Keep the reference's layout, colors, proportions and style. Then apply MY changes below.

=== OUTPUT ===
1. One HTML code block containing all slides (single file, slides separated by <!-- slide -->). No explanation inside the code block.
2. After it, a table with columns: Slide | Element number (1-based, in DOM order among elements that have data-type) | What it is | data-order used. Also suggest one slide transition for the deck (fade / push / wipe / none).
3. List any limitation or approximation you made.

Also suggest one slide transition for the deck (e.g. fade, push, wipe, morph, vortex, ripple, doors, none)."""


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        b = json.dumps({"base": BASE_PROMPT}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "public, max-age=300, s-maxage=3600")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)