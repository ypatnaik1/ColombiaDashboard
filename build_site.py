from pathlib import Path
import argparse, base64, json, shutil, zipfile

parser = argparse.ArgumentParser(description='Build the static Pages site from notebook outputs.')
parser.add_argument('notebook', help='Path to the executed Colombia notebook')
parser.add_argument('project_archive', help='Path to the project ZIP containing output/bogota_accessibility.html')
parser.add_argument('--output', default='docs', help='Site output directory (default: docs)')
args = parser.parse_args()
notebook = Path(args.notebook).resolve()
archive = Path(args.project_archive).resolve()
docs = Path(args.output).resolve()
package = docs.parent
assets = docs / 'assets'
images = assets / 'images'
images.mkdir(parents=True, exist_ok=True)

nb = json.loads(notebook.read_text())
figure_specs = [
    (6, 'colombia-context.png'),
    (9, 'urban-study-areas.png'),
    (14, 'population-raster.png'),
    (15, 'population-density.png'),
    (17, 'street-networks.png'),
    (26, 'three-kilometer-journeys.png'),
]
for cell_index, filename in figure_specs:
    image = None
    for output in nb['cells'][cell_index].get('outputs', []):
        data = output.get('data', {}).get('image/png')
        if data:
            image = ''.join(data) if isinstance(data, list) else data
            break
    if not image:
        raise RuntimeError(f'Missing saved plot in notebook cell {cell_index}')
    (images / filename).write_bytes(base64.b64decode(image))

with zipfile.ZipFile(archive) as z:
    map_name = 'Colombia Python/output/bogota_accessibility.html'
    (assets / 'bogota-accessibility.html').write_bytes(z.read(map_name))

shutil.copy2(notebook, docs / 'colombiadashboard2.ipynb')

html = '''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Colombia Urban Mobility</title>
<style>
:root{--ink:#17363a;--muted:#607278;--teal:#126b70;--line:#dce5e4;--paper:#f5f8f7}
*{box-sizing:border-box}body{margin:0;color:var(--ink);font:16px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif;background:white}
header{background:#123c40;color:white;padding:38px max(22px,calc((100vw - 1120px)/2))}header p{margin:8px 0 0;color:#e2efee;max-width:760px}header h1{margin:0;font-size:clamp(2rem,4vw,3rem);line-height:1.1}.eyebrow{text-transform:uppercase;letter-spacing:.12em;font-size:.76rem;color:#b6d2d0;margin-bottom:8px}
main{max-width:1120px;margin:0 auto;padding:26px 22px 60px}section{margin-bottom:40px}h2{font-size:1.45rem;margin:0 0 5px}.intro{color:var(--muted);margin:0 0 15px;max-width:800px}.mapframe{width:100%;height:650px;border:1px solid var(--line);border-radius:12px;background:var(--paper)}.note{font-size:.88rem;color:var(--muted);margin-top:8px}.gallery{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px}.figure{margin:0;border:1px solid var(--line);border-radius:11px;overflow:hidden;background:white}.figure img{display:block;width:100%;height:auto}.figure figcaption{padding:11px 14px 13px}.figure strong{display:block;margin-bottom:2px}.figure span{color:var(--muted);font-size:.9rem}.source{border-top:1px solid var(--line);padding-top:14px;color:var(--muted);font-size:.85rem}
a{color:var(--teal)}
@media(max-width:700px){main{padding:20px 14px 45px}.gallery{grid-template-columns:1fr}.mapframe{height:520px}}
</style>
</head>
<body>
<header><div class="eyebrow">Colombia · Urban mobility</div><h1>Urban Mobility Explorer</h1><p>Population patterns, modeled driving accessibility, and street networks across five Colombian cities.</p></header>
<main>
<section><h2>Accessibility map</h2><p class="intro">This saved map shows a 5-minute modeled driving-accessibility surface for Bogotá, with sampled journeys and major roads. It was exported from the Python notebook.</p><iframe class="mapframe" src="assets/bogota-accessibility.html" title="Bogotá driving accessibility map" loading="lazy"></iframe><p class="note">The map is a static export. Its selected city and time threshold do not change on the website.</p></section>
<section><h2>Analysis maps</h2><p class="intro">The maps and chart below show the study areas, population estimates, and street networks used in the analysis.</p><div class="gallery">
<figure class="figure"><img src="assets/images/colombia-context.png" alt="Colombia map showing five selected city study areas"><figcaption><strong>Study area</strong><span>Five Colombian cities selected for comparison.</span></figcaption></figure>
<figure class="figure"><img src="assets/images/urban-study-areas.png" alt="Urban study boundaries for five cities"><figcaption><strong>Urban boundaries</strong><span>Urban footprints define each city’s analysis area.</span></figcaption></figure>
<figure class="figure"><img src="assets/images/population-raster.png" alt="Population estimates mapped for five cities"><figcaption><strong>Estimated population</strong><span>WorldPop 2025 estimates shown on a shared scale.</span></figcaption></figure>
<figure class="figure"><img src="assets/images/population-density.png" alt="Population density chart comparing five cities"><figcaption><strong>Population density</strong><span>Estimated residents per square kilometer.</span></figcaption></figure>
<figure class="figure"><img src="assets/images/street-networks.png" alt="OpenStreetMap road networks for five cities"><figcaption><strong>Street networks</strong><span>Mapped roads used to estimate driving times.</span></figcaption></figure>
<figure class="figure"><img src="assets/images/three-kilometer-journeys.png" alt="Comparison of road distance and estimated driving time for sampled journeys"><figcaption><strong>Sampled journeys</strong><span>Road distance and modeled drive time for journeys about 3 km apart in a straight line.</span></figcaption></figure>
</div></section>
<p class="source">Sources: DANE MGN 2025 · WorldPop 2025 · OpenStreetMap. Accessibility uses modeled road travel times, not live traffic. <a href="colombiadashboard2.ipynb">View the Python notebook</a>.</p>
</main>
</body>
</html>'''
(docs / 'index.html').write_text(html)

readme = '''# Colombia Urban Mobility Pages site\n\nThis is a minimal static website built from the saved Python notebook outputs. The notebook and PyDeck create the maps and figures; this page arranges those exports with short captions. No Docker, Panel server, or separate frontend code is needed.\n\n## Publish on GitHub Pages\n\n1. Unzip this package.\n2. Copy the `docs` folder into the root of your GitHub repository.\n3. Open repository **Settings → Pages**.\n4. Under **Build and deployment**, select **Deploy from a branch**.\n5. Choose your main branch and the `/docs` folder, then save.\n6. Open the site URL shown in **Settings → Pages** after the build completes.\n\nThe map is a static PyDeck export set to Bogotá and five minutes; the gallery figures are saved notebook outputs. To change the map state, update the Python notebook, rerun its export cell, and replace `docs/assets/bogota-accessibility.html`.\n'''
(package / 'README.md').write_text(readme)

print('Built GitHub Pages files in:', docs)
print('Map HTML:', (assets / 'bogota-accessibility.html').stat().st_size)
print('Figure assets:', len(list(images.glob('*.png'))))
