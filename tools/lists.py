"""The public lists of RULES.md section 2 as they stand today, kept as they came: lists/<name>.gz and lists/LISTS.json (address, time, sha256).

    python tools/lists.py          a list that is already there is not asked for again"""
import datetime, gzip, hashlib, json, os, subprocess, sys, time, urllib.request
HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lists")
AGENT = "open-projects-list-check/1.0"
LANGUAGES = ("Python", "TypeScript", "Rust")


def web(address):
    with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": AGENT}), timeout=60) as answer:
        return answer.read()


def github(path):
    """GitHub's API through gh, which holds the sign-in itself."""
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_TOKEN"}
    return subprocess.run(["gh", "api", path], env=env, stdout=subprocess.PIPE, check=True).stdout


def head(repo):
    return json.loads(github(f"repos/{repo}/commits?per_page=1"))[0]["sha"]


def sources():
    yield "pypi-top.json", lambda: "https://hugovk.github.io/top-pypi-packages/top-pypi-packages.min.json", web
    yield "npm-top.js", lambda: f"https://raw.githubusercontent.com/wooorm/npm-high-impact/{head('wooorm/npm-high-impact')}/lib/top-download.js", web
    for page in range(1, 6):
        yield f"crates-{page}.json", lambda page=page: f"https://crates.io/api/v1/crates?sort=recent-downloads&per_page=100&page={page}", web
    for language in LANGUAGES:
        for page in (1, 2):
            yield f"stars-{language}-{page}.json", lambda language=language, page=page: f"search/repositories?q=language:{language}&sort=stars&order=desc&per_page=100&page={page}", github
    yield "spdx.json", lambda: f"https://raw.githubusercontent.com/spdx/license-list-data/{head('spdx/license-list-data')}/json/licenses.json", web


def main():
    os.makedirs(HERE, exist_ok=True)
    index = os.path.join(HERE, "LISTS.json")
    known = json.load(open(index, encoding="utf-8")) if os.path.exists(index) else {}
    for name, address, ask in sources():
        if name in known:
            continue
        address = address()
        data = ask(address)
        with open(os.path.join(HERE, name + ".gz"), "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as packed:
            packed.write(data)
        known[name] = {"address": address, "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        with open(index, "w", encoding="utf-8", newline="\n") as f:
            json.dump(known, f, indent=2)
            f.write("\n")
        print(name, len(data), known[name]["sha256"][:12])
        time.sleep(1.1)  # crates.io asks for one request a second


if __name__ == "__main__":
    sys.exit(main())
