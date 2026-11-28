# Auto-update setup

`scripts/build.py` rebuilds `assets/*.svg` **and `README.md`** from your live GitHub data. The workflow in
`.github/workflows/update.yml` runs it every day and commits any change. Do not edit `README.md` by hand: the script overwrites it.
To change the layout or text, edit `scripts/build.py` (the tagline is the `PROFILE_TAGLINE` setting or the `TAGLINE` constant).

## One-time setup
1. Push this folder to your profile repo (`iamhanzalah86/iamhanzalah86`).
2. **Count private contributions (optional).** Create a classic token at github.com/settings/tokens with the `read:user` scope.
   In the repo go to Settings, Secrets and variables, Actions, New repository secret. Name it `PROFILE_TOKEN` and paste the token.
   Also make sure your profile setting "Include private contributions on my profile" is on (profile, Contribution settings).
   Without the secret the workflow still runs and counts **public** activity only.
3. Open the Actions tab, choose "Update profile" and click "Run workflow" once to check it works.

## Notes
- Scheduled workflows are paused by GitHub after 60 days without repository activity. A run that changes nothing makes no commit, so
  if you stop pushing for a long time, re-enable it from the Actions tab.
- Test the layout offline: `python scripts/build.py --fixture tests/fixture.json`.
- Language percentages are each language's share of code size across your public, non-forked repositories (top 5).
- Missions are your public, non-forked repos, sorted by stars, then by most recent push. The profile repo itself is skipped.
