# watchlist

A small command-line film watchlist. You add films, list them, mark them watched,
and ask it what to watch next. If you give it an AI key it asks the model for a pick
and a one-line reason; without a key it just picks the next unwatched film in a
franchise you have already started.

It is one Python file, it uses only the standard library, and it stores everything
in a `watchlist.json` file next to the script. Nothing to install.

## Run it

You need Python 3. Check you have it:

```bash
python3 --version
```

Then, in this folder:

```bash
python3 watchlist.py list
```

## Use it

Add a film. The title goes in quotes, `--franchise` and `--year` are optional:

```bash
python3 watchlist.py add "Inception" --franchise Nolan --year 2010
python3 watchlist.py add "Dune" --year 2021
```

See the list. `[x]` means watched:

```bash
python3 watchlist.py list
```

Mark one as watched. You only need part of the title:

```bash
python3 watchlist.py watch "incep"
```

Ask what to watch next:

```bash
python3 watchlist.py next
```

To start with a few films already on the list, copy the sample file over:

```bash
cp watchlist.sample.json watchlist.json
```

## Give it an AI key (optional)

Without a key, `next` works on its own. With a key, `next` asks Claude or ChatGPT
to pick a film and say why in one line.

1. Make a key: [console.anthropic.com](https://console.anthropic.com) for Claude,
   or [platform.openai.com](https://platform.openai.com) for ChatGPT. Both give you
   some free credit to start and charge per use after that, so keep an eye on it.
2. Put the key in an environment variable for the terminal you are using:

```bash
# Claude
export ANTHROPIC_API_KEY="your-key-here"

# or ChatGPT
export OPENAI_API_KEY="your-key-here"
```

3. Run `python3 watchlist.py next` again.

The key stays in your terminal session. Do not paste it into a file that you commit.
If `next` cannot reach the model it prints a note and picks from your list instead,
so it never breaks.

If the model name has moved on since this was written, set it yourself:

```bash
export WATCHLIST_MODEL="claude-sonnet-4-5"   # or whatever model you want
```

## Where to change things

- **The data file** is `watchlist.json` in the same folder as the script. Open it and
  edit it by hand if you like; it is plain JSON.
- **How it picks without a key** is `simple_pick()` in `watchlist.py`. Change it if you
  want a different rule, for example newest film first.
- **What it asks the model** is the `prompt` string in `ask_model()`. Try adding
  "I have two hours" or "I want something funny" and see how the answer changes.
- **The model** is the `WATCHLIST_MODEL` environment variable, or the default in
  `ask_model()`.
- **New commands** are added in `main()`: a parser, then a function above it. Copy
  `cmd_list` as a starting point.

## How it works

Four small pieces, and that is the whole program:

1. `load_films()` and `save_films()` read and write the JSON file.
2. `cmd_add`, `cmd_list`, `cmd_watch` are the three commands that change or show the list.
3. `simple_pick()` is the rule used when there is no AI key.
4. `ask_model()` sends the list to Claude or ChatGPT with `urllib` from the standard
   library, and `cmd_next` prints whatever it gets back.

Built with help from Instinct.
