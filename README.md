# Emma Rival Radar (password-protected, hosted on GitHub Pages)

Collects 7 rival brands every morning on GitHub's servers and publishes the dashboard at a permanent link.
Everything on that public link (page and data) is **encrypted**. Without the team password a visitor sees only a login box.
Nothing runs on your laptop and no admin rights are needed.

## One-time setup (about 15 minutes, all in the browser)

1. github.com -> **New repository** -> name `emma-rival-radar` -> **Public** (GitHub's free plan needs this for Pages) -> create.
2. Choose a strong team password: **a phrase of 4+ random words or 16+ characters**, e.g. `lantern-copper-ridge-mango-42`.
   A short or guessable password is the one real weakness, because the encrypted files are public.
3. Repo **Settings -> Secrets and variables -> Actions -> New repository secret**. Name: `SITE_PASSWORD`. Value: your password. Save.
4. Upload this folder's contents: **Add file -> Upload files**, drag everything in, commit.
5. Add the hidden workflow by hand (Windows and browsers often skip hidden folders): **Add file -> Create new file**, name it
   `.github/workflows/refresh.yml`, paste in the contents of that file from this zip, commit.
6. **Settings -> Pages -> Source: GitHub Actions**.
7. **Actions** tab -> "Refresh Emma Rival Radar" -> **Run workflow**. After a few minutes your link is
   `https://<your-username>.github.io/emma-rival-radar/`. Share the link and the password with your team (send them separately).

The first run starts the history from today, so change alerts begin from day 2.

## What happens after that

- **Every day at 06:00 IST** the six automatic brands (Emma, SleepyCat, Sleepyhead, The Sleep Company, Flo, Sleepwell) are collected,
  retried once after 10 minutes if a site rate-limits, and the page is republished. The saved history is stored in the repo as an
  encrypted file (`data/history.enc`).
- Open dashboards re-check for new data every 10 minutes. Team members type the password once per browser session
  (or tick "Remember on this device").

## Wakefit (manual, ~2 minutes)

wakefit.co blocks all server traffic, so read it from a normal browser:
1. Open https://www.wakefit.co/mattress, press F12 -> Console.
2. Paste the contents of `wakefit_console.js`, press Enter, wait 1-2 minutes. `wakefit-today.json` downloads.
3. In the repo open `data/` -> **Add file -> Upload files** -> upload it, commit. The site rebuilds itself in a couple of minutes.
Skip a day and only Wakefit shows as missing.

## Things to know

- **It is a shared password, not individual logins.** Anyone who has it can open the dashboard, and you cannot see who. If someone leaves,
  change the `SITE_PASSWORD` secret, delete `data/history.enc` (history restarts), and run the workflow. Share the new password.
- The repo is public, so the code, the competitor list, and the Wakefit file you upload are visible. The dashboard, price history and
  commentary are encrypted. Wakefit prices are public information on their website anyway.
- If you change the password without deleting `data/history.enc`, the workflow stops with a clear message instead of losing history.
- GitHub pauses scheduled jobs in public repos after 60 days without repo activity. Daily history commits normally prevent that;
  if it ever stops, press "Run workflow" once.
- Later, if IT can host it behind Microsoft login, the same files move across and the password screen can be dropped.
