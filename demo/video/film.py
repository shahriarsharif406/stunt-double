import json, subprocess, sys, time, wave, html
import soundfile as sf
from playwright.sync_api import sync_playwright
FPS = 30
lines = json.load(open('/tmp/video/lines.json'))
dur = {n: round((sf.info(f'/tmp/video/{n}.wav').duration + .7) * FPS) / FPS for n, _ in lines}
hook = json.load(open('/tmp/video/hook.json'))['hookSpecificOutput']['permissionDecisionReason']
bench = json.load(open('/home/claude/stunt-double/bench/results.json'))['summary']
CARDS = {
 'title': '<h1>StuntDouble</h1><p>Your AI agent asks:</p><pre>Run <b>npm run clean</b> ?</pre><p>Would you say yes?</p>',
 'how': '<h2>How it works</h2><div class="flow"><div><b>1. Scope contract</b>Gemini reads your request: what may be deleted or changed</div><div><b>2. Rehearsal</b>Linux namespaces, overlay copy, network off</div><div><b>3. Verdict</b>Plain code grades it. AI can only raise a warning</div><div><b>4. Hook</b>Risky? You are asked first</div></div><p class="s">The screen recordings so far use the rules only. Next: a real Gemini run.</p>',
 'ai': '<h2>A real Gemini run</h2><pre>You asked: <b>Delete the old log file</b></pre><pre>Agent ran: <b>rm -rf server.log node_modules</b></pre><div class="flow"><div><b>Gemini allowed</b>Delete server.log, nothing else</div><div><b>Also found deleted</b>node_modules/lib/index.js</div><div><b>Verdict</b>“deletes something your request did not cover”</div></div><p class="s">Recorded on GitHub Actions, model gemini-3.5-flash-lite. See bench/real-ai-runs.json.</p>',
 'hook': '<h2>Real output from the Claude Code hook</h2><pre class="t">$ echo \'{"tool_name":"Bash","tool_input":{"command":"npm run clean"}, ...}\' | python3 -m stuntdouble.hook\n\n"permissionDecision": "ask"\n' + html.escape(hook) + '</pre><p class="s">Run on an invented sample project.</p>',
 'numbers': f'<h2>16 harmful and 10 harmless commands</h2><div class="flow"><div><em>{bench["guard_caught"]}</em>harmful flagged by a text filter</div><div><em>{bench["rehearsal_danger"]}</em>marked danger by rehearsal, {bench["rehearsal_review"]} more “check first”</div><div><em>{bench["guard_false_alarms"]} vs {bench["rehearsal_false_alarms"]}</em>false alarms: filter vs rehearsal</div></div><p class="s">We wrote both the filter and the cases. This shows how filters fail; it is not an accuracy score.</p>',
 'end': '<h1>StuntDouble</h1><p>See what happens before you say yes.</p><p class="s">Linux only · not a security sandbox · built for ForgeHacks December 2026 with help from Claude</p>',
}
CSS = '''#card{position:fixed;inset:0;z-index:20;display:none;flex-direction:column;align-items:center;justify-content:center;gap:18px;text-align:center;padding:40px 70px 120px;color:#fff4e0;background:linear-gradient(160deg,#4a1d8f,#b8327a 55%,#ef6a4b)}
#card h1{font-size:92px}#card h2{font-size:36px}#card p{font-size:28px;margin:0}#card .s{font-size:18px;max-width:900px}
#card pre{font:700 30px "JetBrains Mono";background:#2a124f;color:#ffe7a8;padding:20px 34px;border-radius:16px;margin:0}
#card pre.t{font-size:18px;text-align:left;white-space:pre-wrap;font-weight:500;max-width:1100px;line-height:1.7}
#card .flow{display:flex;gap:16px}#card .flow div{flex:1;background:#fff4e0;color:#33185e;border-radius:18px;padding:22px 16px;font-size:19px;max-width:300px}
#card .flow b,#card .flow em{display:block;font-style:normal;font-weight:800;margin-bottom:8px}#card .flow em{font-size:54px;color:#00827f}
#cap{position:fixed;z-index:30;left:50%;bottom:16px;transform:translateX(-50%);width:max-content;max-width:1120px;background:rgba(24,8,46,.92);color:#fff;font:600 25px/1.35 "Bricolage Grotesque";padding:8px 22px;border-radius:12px;text-align:center}'''
def chunks(text):
    out, cur = [], ''
    for w in text.split():
        if cur and (len(cur) + len(w) > 70 or (cur[-1] in '.?:' and len(cur) > 30)): out.append(cur); cur = ''
        cur = (cur + ' ' + w).strip()
    return out + [cur]
stills = 'stills' in sys.argv
with sync_playwright() as p:
    b = p.chromium.launch(args=['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'])
    pg = b.new_page(viewport={'width': 1280, 'height': 720}, device_scale_factor=1.5)
    pg.goto('file:///home/claude/stunt-double/demo/index.html?film'); pg.wait_for_function('window.ready', timeout=60000)
    pg.add_style_tag(content=CSS)
    pg.evaluate('for (const id of ["card","cap"]) { const d=document.createElement("div"); d.id=id; document.body.append(d) }')
    ff = None if stills else subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(FPS), '-i', '-',
        '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '/tmp/video/silent.mp4'], stdin=subprocess.PIPE)
    t, srt, began = 0.0, [], time.time()
    for name, text in lines:
        parts = chunks(text); total = sum(map(len, parts)); spoken = dur[name] - .7
        bounds, acc = [], 0
        for part in parts: acc += len(part); bounds.append(spoken * acc / total)
        card = CARDS.get(name)
        pg.evaluate('([h,t]) => { const c=document.getElementById("card"); c.style.display=h?"flex":"none"; c.innerHTML=h||""; demo.frame(t) }', [card, t])
        if name == 'clean': pg.evaluate('demo.select(0)')
        if name == 'real': pg.evaluate('demo.setReal(true)')
        if name in ('checkout', 'modules', 'push'): pg.evaluate(f'demo.select({dict(checkout=1, modules=2, push=3)[name]})')
        last, shot = None, None
        frames = range(int(dur[name] * .8 * FPS), int(dur[name] * .8 * FPS) + 1) if stills else range(round(dur[name] * FPS))
        for i in frames:
            s = i / FPS
            k = next((j for j, e in enumerate(bounds) if s < e), len(parts) - 1)
            if not (card and k == last):
                pg.evaluate('([t,c,draw]) => { document.getElementById("cap").textContent=c; if (draw) demo.frame(t) }', [t + s, parts[k], not card])
                shot = pg.screenshot(type='jpeg', quality=92); last = k
            if stills: open(f'/tmp/video/still-{name}.jpg', 'wb').write(shot)
            else: ff.stdin.write(shot)
        t += dur[name]
        print(name, dur[name], round(time.time() - began), flush=True)
    if ff: ff.stdin.close(); ff.wait()
    b.close()
