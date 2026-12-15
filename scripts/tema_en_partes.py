"""Crea el tema en el destino en 2 partes: zip sin los assets pesados (themeCreate) + assets pesados por URL del origen (themeFilesUpsert).
Uso: python3 -I tema_en_partes.py ORIGEN THEME_ORIGEN DESTINO CARPETA "NOMBRE" [LIMITE_BYTES]"""
import json, os, subprocess, sys, tempfile, time, zipfile
src, src_tid, dst, folder, name = sys.argv[1:6]
lim = int(sys.argv[6]) if len(sys.argv) > 6 else 400_000
def gql(store, q, v, mut=False):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf: json.dump(v, tf)
    cmd = ["shopify","store","execute","-s",store,"-j","--variable-file",tf.name,"-q",q] + (["--allow-mutations"] if mut else [])
    r = subprocess.run(cmd, capture_output=True, text=True, stdin=subprocess.DEVNULL); os.unlink(tf.name)
    d = json.loads(r.stdout[r.stdout.index("{"):]); return d.get("data", d)
big = []
zp = os.path.join(tempfile.mkdtemp(), "tema.zip")
with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, fs in os.walk(folder):
        for f in fs:
            p = os.path.join(root, f); rel = os.path.relpath(p, folder)
            top = rel.split(os.sep)[0]
            if top not in ("assets","blocks","config","layout","locales","sections","snippets","templates"): continue
            if top == "assets" and os.path.getsize(p) > lim and not rel.endswith((".liquid",".js",".css",".json",".svg")):
                big.append(rel); continue
            z.write(p, rel)
print("zip", os.path.getsize(zp), "assets pesados aparte", len(big), flush=True)
st = gql(dst, "mutation($i:[StagedUploadInput!]!){stagedUploadsCreate(input:$i){stagedTargets{url resourceUrl parameters{name value}} userErrors{message}}}",
         {"i":[{"filename":"tema.zip","mimeType":"application/zip","resource":"FILE","httpMethod":"POST","fileSize":str(os.path.getsize(zp))}]}, True)["stagedUploadsCreate"]
t = st["stagedTargets"][0]
cmd = ["curl","-s","-w","\n%{http_code}"]
for p in t["parameters"]: cmd += ["--form-string", f"{p['name']}={p['value']}"]
cmd += ["-F", f"file=@{zp}", t["url"]]
out = subprocess.run(cmd, capture_output=True, text=True).stdout
print("upload", out[-300:], flush=True)
r = gql(dst, "mutation($s:URL!,$n:String){themeCreate(source:$s,name:$n,role:UNPUBLISHED){theme{id name processing} userErrors{field message code}}}",
        {"s": t["resourceUrl"], "n": name}, True)["themeCreate"]
print(r, flush=True); tid = r["theme"]["id"]
for _ in range(120):
    time.sleep(5)
    th = gql(dst, "query($id:ID!){theme(id:$id){processing processingFailed role}}", {"id": tid})["theme"]
    if not th["processing"]: print("tema listo", tid, th, flush=True); break
# URLs de los assets pesados en el tema del origen
urls, after = {}, None
Q = '''query($id:ID!,$f:[String!],$after:String){ theme(id:$id){ files(first:50, filenames:$f, after:$after){ pageInfo{hasNextPage endCursor}
 nodes{ filename body{ __typename ... on OnlineStoreThemeFileBodyUrl{url} } } } } }'''
while True:
    d = gql(src, Q, {"id": f"gid://shopify/OnlineStoreTheme/{src_tid}", "f": big, "after": after})["theme"]["files"]
    for n in d["nodes"]: urls[n["filename"]] = n["body"].get("url")
    if not d["pageInfo"]["hasNextPage"]: break
    after = d["pageInfo"]["endCursor"]
falt = [b for b in big if not urls.get(b)]
print("sin url en origen:", falt, flush=True)
todo = [b for b in big if urls.get(b)]
for i in range(0, len(todo), 10):
    part = todo[i:i+10]
    r = gql(dst, "mutation($id:ID!,$files:[OnlineStoreThemeFilesUpsertFileInput!]!){themeFilesUpsert(themeId:$id,files:$files){upsertedThemeFiles{filename} userErrors{filename code message}}}",
            {"id": tid, "files": [{"filename": b, "body": {"type": "URL", "value": urls[b]}} for b in part]}, True)["themeFilesUpsert"]
    print(i+len(part), "subidos", len(r["upsertedThemeFiles"]), "errores", r["userErrors"], flush=True)
print("FIN", tid)
