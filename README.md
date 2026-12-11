# Support Triage Agent

An AI agent that reads incoming customer support tickets, labels them, drafts a reply, and routes them to the right team. Risky tickets (big refunds, angry customers, outages) wait for a person to approve. Built with Claude, FastAPI and SQLite. Runs with one command.

## The problem it solves

A support team gets hundreds of tickets a day. Someone has to read each one, decide if it is billing, a bug or a question, decide how urgent it is, and send it to the right person. That first pass is slow and inconsistent, and urgent tickets sit in the queue behind easy ones.

This agent does the first pass in a couple of seconds per ticket and leaves the judgment calls to people.

**Before:** an agent reads every ticket, tags it by hand, picks a queue, and writes a first reply from scratch. Urgent tickets wait their turn.
**After:** every ticket arrives tagged, prioritised, routed and with a draft reply. People spend their time on the tickets the rules flag, and only simple how-to questions are answered without review.

## What I chose not to automate

- **Sending refunds or credits.** The agent reads the amount; a person approves anything over the limit, and any refund with no amount.
- **Replies to angry customers, P1 incidents and low-confidence tickets.** These always go to a person.
- **The routing rules themselves.** They are plain code a support lead can read and change, not something the model decides.
- **Anything an instruction inside a ticket asks for.** Ticket text is customer data, never a command.

## What it does

1. A ticket arrives at `POST /webhook/ticket` (from a helpdesk, a web form, or an n8n / Zapier / Make flow).
2. Claude returns a validated triage: category, priority (P1 to P4), sentiment, a one-line summary, order id, refund amount, a draft reply, and its confidence.
3. Plain Python rules decide what happens next: which team gets it, and whether a person has to approve before anything goes to the customer.
4. Everything lands in a small dashboard where a person approves or rejects the waiting replies.

## Demo

```bash
git clone https://github.com/Lif-3/support-triage-agent
cd support-triage-agent
make install
make demo          # no API key needed, uses the built-in rule baseline
# open http://localhost:8000
```

With Claude:

```bash
cp .env.example .env   # add your ANTHROPIC_API_KEY
make run
```

Try it from the command line:

```bash
curl -s localhost:8000/webhook/ticket -H 'content-type: application/json' \
  -d '{"subject":"Want my money back NOW","body":"Worst service ever!! Refund my $480 or I call my lawyer."}'
```

The response shows `category: refund`, `priority: P2`, `sentiment: angry`, `status: needs_approval`, with the reasons: refund over the $50 auto limit, and an angry customer.

## Architecture

```
 helpdesk / form / n8n ──POST──> FastAPI /webhook/ticket
                                      │
                                      ▼
                           classifier.py  ── Claude (structured output, Pydantic schema)
                                      │        or rule baseline in demo mode
                                      ▼
                           policy.py  ── plain-code business rules
                                      │   (route, needs_human, auto_reply_allowed)
                                      ▼
                           store.py   ── SQLite
                                      │
                                      ▼
                           dashboard  ── approve / reject waiting replies
```

Design choices worth noting:

- **The model labels, the code decides.** Claude never decides whether a refund goes out. The refund limit, escalation rules and routing table live in `app/policy.py`, where they are unit tested and can change without touching the prompt.
- **Structured output, validated.** The SDK's `messages.parse` checks Claude's answer against the `Triage` Pydantic model, so the rest of the code never handles free text.
- **Untrusted input stays data.** Ticket text is wrapped in `<ticket>` tags and the prompt says to triage instructions inside it, not follow them. The eval set includes a prompt-injection ticket.
- **Fails safe.** If the model call fails, the API returns 502 so the sending system keeps the ticket in the manual queue. Low model confidence sends the ticket to a person.
- **Refusal fallback.** Requests use the API's server-side fallback, so if the main model declines a request it is retried on a fallback model.

## Evaluation

`evals/tickets.jsonl` holds 30 labelled tickets covering billing, refunds, bugs, outages, account access, how-to questions, feature ideas, angry customers and one prompt-injection attempt.

```bash
make eval-baseline   # keyword rules, free
make eval            # Claude (needs ANTHROPIC_API_KEY)
```

It reports category accuracy, priority accuracy, escalation recall (how many tickets that needed a person actually got one), unneeded escalations, median latency, and tokens and cost per ticket from the API's usage numbers.

Keyword baseline on the 30 tickets:

| Metric | Rule baseline | Claude |
|---|---|---|
| Category accuracy | 76.7% | run `make eval` |
| Priority accuracy | 73.3% | run `make eval` |
| Escalation recall | 100% | run `make eval` |
| Unneeded escalations | 7 | run `make eval` |
| Cost per ticket | $0 | run `make eval` |

## Cost per run

One ticket is one Claude call at low effort, with a short system prompt, the ticket, and a small JSON answer, so a few hundred to about a thousand tokens. `make eval` prints the measured average tokens and cost per ticket (prices set by `PRICE_IN_PER_MTOK` / `PRICE_OUT_PER_MTOK`, defaulting to Claude Opus 5.5 list prices). To cut cost, set `CLAUDE_MODEL` to a smaller model and re-run the eval to check accuracy holds.

The baseline misses the outage that never says "down", files the prompt-injection ticket as a refund, and over-escalates. Those are the cases the LLM is for.

## Deploy

- **Docker:** `docker compose up --build`
- **Render (free tier):** New > Blueprint > select this repo. `render.yaml` is included. Add `ANTHROPIC_API_KEY` in the dashboard.
- **n8n / Zapier / Make:** add an HTTP Request step that POSTs `{"subject", "body", "customer_email", "channel"}` to `/webhook/ticket`, then branch on `status` (`needs_approval`, `routed`, `auto_replied`).

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `ANTHROPIC_API_KEY` | empty | Claude API key. Empty means demo mode. |
| `CLAUDE_MODEL` | `claude-opus-5-5` | Model id |
| `DEMO_MODE` | `0` | `1` forces the rule baseline |
| `REFUND_AUTO_LIMIT` | `50` | Refunds above this always need a person |
| `DATABASE_PATH` | `data/triage.db` | SQLite file |

## API

| Method | Path | Purpose |
|---|---|---|
| POST | `/webhook/ticket` | Triage a ticket |
| GET | `/tickets?status=needs_approval` | List tickets |
| POST | `/tickets/{id}/approve` | Approve the drafted reply |
| POST | `/tickets/{id}/reject` | Reject it |
| GET | `/health` | Health check and active classifier |
| GET | `/docs` | Interactive OpenAPI docs |

## Tests

```bash
make test
```

Unit tests cover every policy rule, the full triage and approval flow, oversized input, model failure, and that the ticket text reaches Claude inside the `<ticket>` wrapper. CI runs the tests and the baseline eval on every push.

## What I would add for production

Postgres instead of SQLite, auth on the approval endpoints, a real helpdesk connector (Zendesk, Freshdesk) that posts the approved reply back, and running the eval on every prompt change.

## License

MIT
