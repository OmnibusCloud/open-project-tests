"""Walks the lists by RULES.md section 2 and takes twelve projects a language: picks/<language>.json says of every one met whether it was taken, or why not.

    python tools/pick.py [language...]       (all three at the same time)"""
import concurrent.futures, datetime, gzip, json, os, re, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request
from lists import AGENT, HERE as LISTS, LANGUAGES
PICKS = os.path.join(os.path.dirname(LISTS), "picks")
DAY = datetime.datetime(2026, 12, 22, tzinfo=datetime.timezone.utc)
SINCE = DAY.replace(year=2024)
SMALLEST, LARGEST, BY_DOWNLOADS, BY_STARS, OF_ONE_OWNER = 100_000, 5_000_000, 8, 4, 2
LINK = re.compile(r"github\.com[/:]([A-Za-z0-9][A-Za-z0-9-]*)/([A-Za-z0-9._-]+)", re.I)
NOT_OWNERS = {"sponsors", "orgs", "topics", "features", "apps", "marketplace"}


def read(name):
    with gzip.open(os.path.join(LISTS, name + ".gz"), "rt", encoding="utf-8") as f:
        return f.read()


OSI = {x["licenseId"].lower() for x in json.loads(read("spdx.json"))["licenses"] if x.get("isOsiApproved")}


def approved(expression):
    """Whether an SPDX expression is approved by the OSI: one side of an OR is enough, every side of an AND is needed. A slash is the old OR of crates."""
    words = re.findall(r"\(|\)|[^\s()]+", (expression or "").replace("/", " OR "))
    at = 0

    def either():
        nonlocal at
        value = both()
        while at < len(words) and words[at].upper() == "OR":
            at += 1
            right = both()
            value = value or right
        return value

    def both():
        nonlocal at
        value = one()
        while at < len(words) and words[at].upper() == "AND":
            at += 1
            right = one()
            value = value and right
        return value

    def one():
        nonlocal at
        if at >= len(words):
            raise ValueError("ends early")
        word = words[at]
        at += 1
        if word == "(":
            value = either()
            if at >= len(words) or words[at] != ")":
                raise ValueError("no closing bracket")
            at += 1
            return value
        if at + 1 < len(words) and words[at].upper() == "WITH":
            at += 2
        return word.lower() in OSI

    try:
        value = either()
    except ValueError:
        return False
    return value and at == len(words)


def github_name(link):
    found = LINK.search(link or "")
    if not found or found[1].lower() in NOT_OWNERS:
        return None
    return f"{found[1]}/{re.sub(r'[.]git$', '', found[2])}"


def web(address):
    for wait in (2, 5, 15, None):
        try:
            with urllib.request.urlopen(urllib.request.Request(address, headers={"User-Agent": AGENT}), timeout=40) as answer:
                return json.loads(answer.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if wait is None:
                raise
        except (urllib.error.URLError, TimeoutError):
            if wait is None:
                raise
        time.sleep(wait)


def github(path):
    """None when GitHub has no such thing; any other failure ends the walk: a project is never passed over because a call failed."""
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_TOKEN"}
    for wait in (2, 5, 15, None):
        done = subprocess.run(["gh", "api", path], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if done.returncode == 0:
            return json.loads(done.stdout)
        words = done.stderr.decode(errors="replace")
        if re.search(r"HTTP (404|451)", words):
            return None
        if re.search(r"HTTP 409", words):  # an empty repository has no commits
            return []
        if wait is None:
            raise RuntimeError(f"{path}: {words.strip()[:200]}")
        time.sleep(wait)


def of_pypi():
    for rank, row in enumerate(json.loads(read("pypi-top.json"))["rows"], 1):
        yield rank, row["project"], pypi


def pypi(name):
    page = web(f"https://pypi.org/pypi/{urllib.parse.quote(name)}/json")
    if page is None:
        return None, None
    info = page["info"]
    links = {re.sub(r"[^a-z]", "", k.lower()): v for k, v in (info.get("project_urls") or {}).items()}
    source = [v for k, v in links.items() if any(w in k for w in ("source", "repo", "code", "github"))]
    home = [v for k, v in links.items() if k.startswith("home")] + [info.get("home_page")]
    return next((g for g in map(github_name, source + home + list(links.values())) if g), None), info.get("license_expression") or info.get("license")


def of_npm():
    text = read("npm-top.js")
    for rank, name in enumerate(re.findall(r"^\s*'([^']+)',?\s*$", text, re.M), 1):
        yield rank, name, npm


def npm(name):
    page = web("https://registry.npmjs.org/" + urllib.parse.quote(name, safe="@") + "/latest")
    if page is None:
        return None, None
    link, licence = page.get("repository"), page.get("license")
    link = link.get("url") if isinstance(link, dict) else link
    if link and re.fullmatch(r"(github:)?[A-Za-z0-9-]+/[A-Za-z0-9._-]+", link):  # npm's short form
        link = "github.com/" + link.split(":")[-1]
    return github_name(link), licence if isinstance(licence, str) else None


def of_crates():
    rank = 0
    for page in range(1, 6):
        for crate in json.loads(read(f"crates-{page}.json"))["crates"]:
            rank += 1
            yield rank, crate["id"], lambda _, crate=crate: (github_name(crate.get("repository")) or github_name(crate.get("homepage")), CRATE(crate))


def CRATE(crate):
    """The licence stands with the version, a call of its own: asked for only when GitHub names none."""
    def ask():
        time.sleep(1.1)
        page = web(f"https://crates.io/api/v1/crates/{crate['id']}/{crate['max_version']}")
        return page and page["version"].get("license")
    return ask


def of_stars(language):
    rank = 0
    for page in (1, 2):
        for repo in json.loads(read(f"stars-{language}-{page}.json"))["items"]:
            rank += 1
            yield rank, repo["full_name"], lambda _, repo=repo: (repo["full_name"], None)


def look(language, repo, licence, taken, seen):
    """(facts, why not); why is None for one that is taken."""
    key = repo.lower()
    if key not in seen:
        seen[key] = github(f"repos/{repo}")
    about = seen[key]
    if not about:
        return {}, "GitHub has no such public repository"
    name = about["full_name"]
    facts = {"repository": name}
    if name.lower() in (t["repository"].lower() for t in taken):
        return facts, "its repository is taken already"
    if about["private"]:
        return facts, "not public"
    if about["archived"]:
        return facts, "archived"
    spdx = (about.get("license") or {}).get("spdx_id")
    if spdx in (None, "NOASSERTION"):
        spdx = licence() if callable(licence) else licence
        spdx = spdx and spdx.strip()[:80]
    facts["licence"] = spdx
    if not approved(spdx):
        return facts, "no licence approved by the OSI was named"
    if "sizes:" + key not in seen:
        seen["sizes:" + key] = github(f"repos/{name}/languages") or {}
    sizes = seen["sizes:" + key]
    first = max(sizes, key=sizes.get) if sizes else None
    facts.update(first=first, bytes=sizes.get(language, 0))
    if first != language:
        return facts, f"its first language is {first}"
    if facts["bytes"] < SMALLEST:
        return facts, "smaller than 100 KB"
    if facts["bytes"] > LARGEST:
        return facts, "larger than 5 MB"
    newest = github(f"repos/{name}/commits?per_page=1&sha={urllib.parse.quote(about['default_branch'])}")
    if not newest:
        return facts, "no commits"
    facts.update(commit=newest[0]["sha"], committed=newest[0]["commit"]["committer"]["date"], stars=about["stargazers_count"])
    if datetime.datetime.fromisoformat(facts["committed"].replace("Z", "+00:00")) < SINCE:
        return facts, "no commit in 24 months"
    owner = name.split("/")[0].lower()
    if sum(t["repository"].split("/")[0].lower() == owner for t in taken) >= OF_ONE_OWNER:
        return facts, "its owner has two already"
    return facts, None


def walk(language):
    taken, met, seen = [], [], {}
    started = time.time()
    lists = {"Python": of_pypi, "TypeScript": of_npm, "Rust": of_crates}
    for kind, entries, wanted in (("downloads", lists[language](), BY_DOWNLOADS), ("stars", of_stars(language), BY_STARS)):
        count = 0
        for rank, name, ask in entries:
            if count == wanted:
                break
            repo, licence = ask(name)
            facts, why = look(language, repo, licence, taken, seen) if repo else ({}, "names no repository on GitHub")
            row = {"list": kind, "rank": rank, "name": name, **facts, **({"passed over": why} if why else {"taken": True})}
            met.append(row)
            if not why:
                taken.append(row)
                count += 1
                print(f"{language} {len(taken):2} {kind} {rank:4} {name}: {facts['repository']} {facts['bytes']:,} bytes, {facts['licence']}", flush=True)
        if count < wanted:
            print(f"{language}: the list of {kind} ended with {count} of {wanted}", flush=True)
    os.makedirs(PICKS, exist_ok=True)
    with open(os.path.join(PICKS, language + ".json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump({"language": language, "walked": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "taken": taken, "met": met}, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"{language}: met {len(met)}, took {len(taken)}, {time.time() - started:.0f} s", flush=True)


if __name__ == "__main__":
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for one in [pool.submit(walk, x) for x in (sys.argv[1:] or LANGUAGES)]:
            one.result()
