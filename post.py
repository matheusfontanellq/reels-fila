import json, os, sys, time, datetime, urllib.request, urllib.parse, urllib.error

IG = os.environ["IG_USER_ID"]
TOKEN = os.environ["IG_TOKEN"]
GH = os.environ["GITHUB_TOKEN"]
REPO = os.environ["GITHUB_REPOSITORY"]
API = "https://graph.facebook.com/v25.0"
TAG = "fila"


def req(url, data=None, headers=None, method=None):
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    r = urllib.request.Request(url, data=body, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            t = resp.read()
            return json.loads(t) if t else {}
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, e.read().decode()[:800])
        raise


def gh(path, method="GET"):
    return req(f"https://api.github.com/repos/{REPO}{path}", method=method,
               headers={"Authorization": f"Bearer {GH}", "Accept": "application/vnd.github+json"})


today = (datetime.datetime.utcnow() - datetime.timedelta(hours=3)).date().isoformat()
fila = json.load(open("fila.json"))
item = next((x for x in fila if x["status"] == "pendente" and x["data"] <= today), None)
if not item:
    print("Nada para postar hoje.")
    sys.exit(0)
print("Postando", item["arquivo"])

video_url = f"https://github.com/{REPO}/releases/download/{TAG}/{item['arquivo']}"
c = req(f"{API}/{IG}/media", {
    "media_type": "REELS", "video_url": video_url, "caption": item["legenda"],
    "share_to_feed": "false", "trial_params": json.dumps({"graduation_strategy": "MANUAL"}),
    "access_token": TOKEN})
cid = c["id"]

for _ in range(40):
    time.sleep(15)
    s = req(f"{API}/{cid}?fields=status_code,status&access_token={urllib.parse.quote(TOKEN)}")
    print("status", s.get("status_code"))
    if s.get("status_code") == "FINISHED":
        break
    if s.get("status_code") == "ERROR":
        item["status"] = "erro"
        item["detalhe"] = s.get("status", "")
        json.dump(fila, open("fila.json", "w"), ensure_ascii=False, indent=1)
        sys.exit(1)
else:
    print("Tempo esgotado; tenta de novo no próximo horário.")
    sys.exit(1)

p = req(f"{API}/{IG}/media_publish", {"creation_id": cid, "access_token": TOKEN})
item["status"] = "postado"
item["media_id"] = p.get("id")
item["postado_em"] = datetime.datetime.utcnow().isoformat(timespec="minutes") + "Z"
json.dump(fila, open("fila.json", "w"), ensure_ascii=False, indent=1)
print("Publicado", p)

try:
    rel = gh(f"/releases/tags/{TAG}")
    for a in rel["assets"]:
        if a["name"] == item["arquivo"]:
            gh(f"/releases/assets/{a['id']}", method="DELETE")
            print("Vídeo apagado do repositório.")
except Exception as e:
    print("Falha ao apagar vídeo:", e)
