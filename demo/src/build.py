"""Bundle the demo into one offline HTML file: python3 demo/src/build.py <node_modules dir>"""
import base64, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__))
mods = sys.argv[1]
js = subprocess.run([os.path.join(mods, ".bin/esbuild"), os.path.join(here, "main.js"), "--bundle", "--minify",
                     "--format=iife"], capture_output=True, text=True, check=True,
                    env={**os.environ, "NODE_PATH": mods}).stdout
fonts = ""
for family, pkg, weights in [("Bricolage Grotesque", "bricolage-grotesque", (500, 600, 800)), ("JetBrains Mono", "jetbrains-mono", (500, 600, 700))]:
    for w in weights:
        with open(f"{mods}/@fontsource/{pkg}/files/{pkg}-latin-{w}-normal.woff2", "rb") as fh:
            data = base64.b64encode(fh.read()).decode()
        fonts += f'@font-face{{font-family:"{family}";font-weight:{w};src:url(data:font/woff2;base64,{data}) format("woff2")}}\n'
page = open(os.path.join(here, "page.html")).read()
out = page.replace("/*FONTS*/", fonts).replace("/*APP*/", js.replace("</script", "<\\/script"))
out = out.replace("<script>", '<script>if(location.search.includes("film"))document.body.classList.add("film");', 1)
open(os.path.join(here, "..", "index.html"), "w").write(out)
print(len(out) // 1024, "KB")
