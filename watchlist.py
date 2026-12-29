#!/usr/bin/env python3
"""watchlist.py - a tiny film watchlist you can ask for a recommendation.

Commands:
    add    put a film on the list
    list   show everything on the list
    watch  mark a film as watched
    next   ask what to watch next

The list lives in watchlist.json, next to this file.

Run `python3 watchlist.py --help` to see the options.
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

# The data file sits next to this script, so you can run it from anywhere.
HERE = os.path.dirname(os.path.abspath(__file__))
DATA_FILE = os.path.join(HERE, "watchlist.json")


# ---------------------------------------------------------------- data file

def load_films(path=DATA_FILE):
    """Read the JSON file and return the list of films.

    If the file does not exist yet, return an empty list instead of crashing,
    so the first `add` just works.
    """
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("films", [])


def save_films(films, path=DATA_FILE):
    """Write the list back to disk, indented so you can read it by hand."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"films": films}, f, indent=2, ensure_ascii=False)
        f.write("\n")


def find_film(films, name):
    """Look up one film by title.

    Tries an exact match first, then a partial one. Returns (film, error):
    one of them is always None.
    """
    for film in films:
        if film["title"].lower() == name.lower():
            return film, None
    matches = [f for f in films if name.lower() in f["title"].lower()]
    if len(matches) == 1:
        return matches[0], None
    if not matches:
        return None, "No film matching %r. Run `list` to see what is there." % name
    titles = ", ".join(f["title"] for f in matches)
    return None, "%r matches more than one film: %s" % (name, titles)


# ----------------------------------------------------------------- commands

def cmd_add(args):
    films = load_films()
    for film in films:
        if film["title"].lower() == args.title.lower():
            print("%s is already on the list." % film["title"])
            return
    films.append({
        "title": args.title,
        "franchise": args.franchise or "",
        "year": args.year,
        "watched": False,
    })
    save_films(films)
    print("Added %s. %d film(s) on the list." % (args.title, len(films)))


def cmd_list(args):
    films = load_films()
    if not films:
        print('Nothing on the list yet. Add one:')
        print('  python3 watchlist.py add "Inception" --franchise Nolan --year 2010')
        return
    for film in films:
        mark = "x" if film["watched"] else " "
        extras = ", ".join(str(v) for v in (film.get("franchise"), film.get("year")) if v)
        print("[%s] %s%s" % (mark, film["title"], "  (%s)" % extras if extras else ""))
    watched = sum(1 for f in films if f["watched"])
    print("\n%d watched, %d to go." % (watched, len(films) - watched))


def cmd_watch(args):
    films = load_films()
    film, error = find_film(films, args.title)
    if error:
        print(error)
        return
    film["watched"] = True
    save_films(films)
    print("Marked %s as watched." % film["title"])


# ------------------------------------------------------------ picking a film

def simple_pick(films):
    """Pick without an AI: the next unwatched film in a franchise you have
    already started, or failing that the first unwatched film on the list.

    Returns (film, reason).
    """
    unwatched = [f for f in films if not f["watched"]]
    if not unwatched:
        return None, None
    started = {f.get("franchise") for f in films if f["watched"] and f.get("franchise")}
    for film in unwatched:
        if film.get("franchise") in started:
            return film, "next unwatched one in the %s films you have started" % film["franchise"]
    return unwatched[0], "first unwatched film on your list"


def ask_model(films):
    """Ask Claude or ChatGPT for a pick, using whichever API key is set.

    Returns (title, reason), or (None, None) if there is no key or the call
    fails, so `next` can fall back to simple_pick.
    """
    watched = [f["title"] for f in films if f["watched"]]
    unwatched = [f["title"] for f in films if not f["watched"]]
    prompt = (
        "I am picking a film to watch tonight from my watchlist.\n"
        "Already watched: %s\n"
        "Still to watch: %s\n"
        "Pick exactly one film from the still-to-watch list. Answer with two lines and nothing else: "
        "the film title on the first line, and one short sentence on why on the second."
        % (", ".join(watched) or "nothing yet", ", ".join(unwatched))
    )

    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
    openai_key = os.environ.get("OPENAI_API_KEY")
    if anthropic_key:
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": anthropic_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        body = {
            "model": os.environ.get("WATCHLIST_MODEL", "claude-sonnet-4-5"),
            "max_tokens": 200,
            "messages": [{"role": "user", "content": prompt}],
        }
    elif openai_key:
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Authorization": "Bearer " + openai_key,
            "content-type": "application/json",
        }
        body = {
            "model": os.environ.get("WATCHLIST_MODEL", "gpt-4o-mini"),
            "messages": [{"role": "user", "content": prompt}],
        }
    else:
        return None, None

    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"), headers=headers
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            data = json.load(response)
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError, OSError) as error:
        print("(could not reach the model: %s - picking from the list instead)" % error,
              file=sys.stderr)
        return None, None

    # Claude puts the text in data["content"], ChatGPT in data["choices"].
    if "content" in data:
        text = "".join(block.get("text", "") for block in data["content"])
    else:
        text = data["choices"][0]["message"]["content"]

    lines = [line.strip().strip('"') for line in text.strip().splitlines() if line.strip()]
    if not lines:
        return None, None
    return lines[0], lines[1] if len(lines) > 1 else ""


def cmd_next(args):
    films = load_films()
    if not any(not f["watched"] for f in films):
        print("Everything on the list is watched. Add a few more films.")
        return

    title, reason = ask_model(films)
    # Only trust the model if it named a film that is actually on the list.
    if title:
        film, _ = find_film(films, title)
        if film and not film["watched"]:
            print("Watch next: %s" % film["title"])
            if reason:
                print("Why: %s" % reason)
            print("(picked by %s)" % ("Claude" if os.environ.get("ANTHROPIC_API_KEY") else "ChatGPT"))
            return
        title, reason = None, None

    film, why = simple_pick(films)
    print("Watch next: %s" % film["title"])
    print("Why: %s" % why)
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("OPENAI_API_KEY"):
        print("(picked from your list)")
    else:
        print("(picked from your list - set ANTHROPIC_API_KEY or OPENAI_API_KEY to ask a model)")


# --------------------------------------------------------------------- main

def main():
    parser = argparse.ArgumentParser(description="A small film watchlist.")
    sub = parser.add_subparsers(dest="command", required=True)

    add = sub.add_parser("add", help="put a film on the list")
    add.add_argument("title", help='film title, in quotes: "Inception"')
    add.add_argument("--franchise", default="", help="series it belongs to, e.g. X-Men")
    add.add_argument("--year", type=int, default=None, help="release year")
    add.set_defaults(func=cmd_add)

    listing = sub.add_parser("list", help="show everything on the list")
    listing.set_defaults(func=cmd_list)

    watch = sub.add_parser("watch", help="mark a film as watched")
    watch.add_argument("title", help="film title (part of it is enough)")
    watch.set_defaults(func=cmd_watch)

    nxt = sub.add_parser("next", help="ask what to watch next")
    nxt.set_defaults(func=cmd_next)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
