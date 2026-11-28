import os, glob, shutil

ROOT = os.getcwd()
OUT = os.path.join(ROOT, 'www', 'fonts')
os.makedirs(OUT, exist_ok=True)

TARGETS = [
    ('black-ops-one.woff2',     ['node_modules/@fontsource/black-ops-one/files/*latin-400-normal.woff2',
                                 'node_modules/@fontsource/black-ops-one/files/*latin*.woff2']),
    ('russo-one.woff2',         ['node_modules/@fontsource/russo-one/files/*latin-400-normal.woff2',
                                 'node_modules/@fontsource/russo-one/files/*latin*.woff2']),
    ('orbitron.woff2',          ['node_modules/@fontsource-variable/orbitron/files/*latin-wght-normal.woff2',
                                 'node_modules/@fontsource-variable/orbitron/files/*latin*normal.woff2',
                                 'node_modules/@fontsource-variable/orbitron/files/*latin*.woff2']),
    ('exo-2.woff2',             ['node_modules/@fontsource-variable/exo-2/files/*latin-wght-normal.woff2',
                                 'node_modules/@fontsource-variable/exo-2/files/*latin*normal.woff2']),
    ('exo-2-italic.woff2',      ['node_modules/@fontsource-variable/exo-2/files/*latin-wght-italic.woff2',
                                 'node_modules/@fontsource-variable/exo-2/files/*latin*italic.woff2']),
    ('cinzel-decorative.woff2', ['node_modules/@fontsource/cinzel-decorative/files/*latin-900-normal.woff2',
                                 'node_modules/@fontsource/cinzel-decorative/files/*latin-700-normal.woff2',
                                 'node_modules/@fontsource/cinzel-decorative/files/*latin*.woff2']),
]

total = 0
for dest_name, patterns in TARGETS:
    picked = None
    for pat in patterns:
        hits = sorted(glob.glob(os.path.join(ROOT, pat)))
        # Prefer pure latin (not latin-ext) when multiple match
        pure = [h for h in hits if 'latin-ext' not in os.path.basename(h)]
        if pure:
            picked = pure[0]
            break
        if hits:
            picked = hits[0]
            break
    assert picked and os.path.getsize(picked) > 1024, f'Missing WOFF2 font for {dest_name} (searched {patterns})'
    dest = os.path.join(OUT, dest_name)
    shutil.copy2(picked, dest)
    sz = os.path.getsize(dest)
    total += sz
    print(f'[FONT OK] {dest_name:26s} <- {os.path.basename(picked)} ({sz:,} bytes)')

print(f'[FONT OK] Bundled all 6 offline WOFF2 font files ({total / 1024:.1f} KB total)')
