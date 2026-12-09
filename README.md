# JD Deal Hunter

A GitHub Actions checker for JD Sports UK accessories.

## What it checks
- Bags, including crossbody and waist/bum bags
- Beanies
- All listed sizes and colours

## Deal rules
A product qualifies if its current displayed price is £10 or less, **or** JD displays a previous price showing a discount of at least 40%.

The monitor remembers product URLs it has already alerted on, so it sends one alert per product listing rather than repeating the same alert on every scan.

## Set up Discord alerts
1. Create a Discord webhook in the channel where you want alerts.
2. In this repository, open **Settings → Secrets and variables → Actions → New repository secret**.
3. Set the secret name to `JD_DISCORD_WEBHOOK` and paste the webhook URL as its value.
4. Open **Actions → JD Deal Hunter → Run workflow** to test it.

Do not paste webhook URLs into source code or commit them to GitHub. If an old webhook was committed, delete/regenerate it in Discord.

## Schedule
The workflow is scheduled every 15 minutes. GitHub Actions can delay scheduled jobs, so this is not an every-second or guaranteed real-time service. The first run may take a few minutes.
