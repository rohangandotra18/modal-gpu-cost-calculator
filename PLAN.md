# GPU cost calculator: plan

## Goal
Answer one question for a team running a GPU workload: **is it cheaper on Modal or on an always-on GPU server, and at what traffic does that flip?**

It is a work sample for Modal's GTM Associate role, so it has to do what that job does: take an inbound team's rough numbers, work out if Modal fits, and say so honestly when it does not.

## Who uses it
- A founder or ML engineer with rough traffic numbers.
- Someone on Modal's GTM team, on a call, who wants a link to send afterwards.

## What version 1 does
1. Inputs: GPU, requests per day, GPU seconds per request, requests handled at once, traffic shape, cold start, idle window, CPU and memory.
2. Simulates one day of random arrivals with autoscaling containers. Idle time and cold starts are billed, as Modal bills them.
3. Sizes the always-on fleet for the busiest hour, so 99% of requests start within a wait the user accepts (Erlang C). Requiring no wait at all would buy extra servers and tilt the result toward Modal.
4. Shows both monthly costs, the traffic where the cheaper side changes, and a chart of cost against traffic.
5. Shows the share of requests that hit a cold start, because that is the price of scaling to zero.
6. Puts every setting in the link, so a result can be shared.

## Rules that keep it honest
- Every price has a source link and the date it was checked.
- Modal's CPU and memory charges are included. The servers' prices already include theirs.
- When always-on wins, the page says so in the headline.
- The $30 monthly credit is shown separately, never hidden in the total.
- Limits are written on the page.

## Not in version 1
Storage, egress, reserved or committed discounts, taxes, engineering time, multi-GPU containers, queueing on the always-on side.

## Recurring improvements
| When | What | Done when |
|---|---|---|
| Weekly (Monday) | Price check: compare the live Modal prices with `prices.json` and flag changes | Changed prices are reviewed by a person, then updated with a new date |
| Weekly | Ship one item from the backlog | Tests pass and `CHANGELOG.md` has a line |
| Every 2 weeks | Show it to one person who runs GPU workloads, write down where they got confused | One fix goes to the top of the backlog |
| Monthly | Compare the estimate with a real Modal bill for a small job | The gap is recorded in `CHANGELOG.md` |

Prices are never changed automatically. A page redesign could make the reader pick up a wrong number, so the check only reports.

## Backlog, in order
1. Check the estimate against a real Modal run (needs the account).
2. Paste a CSV of hourly traffic in place of the preset shapes.
3. Spot and reserved prices for the always-on side.
4. Batch job mode: "10,000 files, 20 seconds each, once a night".
5. Preset workloads: LLM chat, image generation, transcription.
6. A mixed option: always-on for the base load, Modal for the peaks.
7. A one-page summary to send after a call.

## Launch steps
1. Build and test locally.
2. Rohan creates a Modal account and runs `modal setup` himself.
3. `modal deploy app.py` gives the public link.
4. Push to GitHub with the README.
5. Add the link to the GTM Associate application.
