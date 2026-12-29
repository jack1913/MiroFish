# Example: a receipt app for accounting offices

The product, companies and people in this example are invented. This is an excerpt that shows the style. A full document has 35 to 45 actors, a quick one 12 to 18.

## What the user gave

> An app called Slipsnap. An accounting office's client photographs a receipt and the app sends the data to the accountant. $25 a month per office. Offices will love it, there is nothing like it. Is it worth launching?

## What Claude proposes before writing

**What I understood:** Slipsnap collects receipt photos from the clients of accounting offices, and the office pays.

| Group | Accounts | What they want | Why they may say no |
|---|---|---|---|
| Owners of small offices | 9 | less typing | fear that clients will not install an app |
| Offices with a large accounting program | 6 | one system | they already have a scanning module |
| The offices' clients (**missing from your description**) | 8 | to be left alone | they would take the photos and gain nothing |
| Office staff (**missing from your description**) | 4 | fewer corrections | checking errors may take longer than typing |
| Software makers, media, groups, associations | 11 | | |
| Papertrail Labs and its founder | 2 | | |

**What I would not take for granted:**
- "Offices will love it": the office benefits, but its client does the work.
- "There is nothing like it": accounting programs may include scanning, and today's competitors also include an envelope and a text message.

**Questions:** 1) What should the simulation help decide? I suggest: whether to start with offices that have no scanning module. 2) Have you talked to any office yet? I assume not.

Write "ok" and I will go with this, or tell me what to change.

## Document to upload

```markdown
# Slipsnap: a new receipt app for accounting offices

In March 2027 Papertrail Labs from Columbus, Ohio, plans to sell Slipsnap to small accounting offices in the United States. Accounting offices receive receipts from clients in envelopes, by email and by text message, often just before a filing deadline.

## The product

Slipsnap, an app by Papertrail Labs, reads the date, amount and seller from a photo of a receipt and passes them to the accounting office. Slipsnap costs $25 a month for the whole office, with no limit on clients. Slipsnap does not do the bookkeeping and does not replace accounting software.

Tom Wilkes is the founder of Papertrail Labs. Tom Wilkes believes that accounting offices will love Slipsnap, but has no proof of it. Tom Wilkes admits that Slipsnap misreads faded receipts and that an accountant has to check the data.

## Possible buyers

The people in this section are invented and show typical situations.

Barbara Olsen runs the accounting office Olsen Ledger in Dayton and employs two people. Barbara Olsen receives receipts in envelopes and types them in during the evening. Barbara Olsen would like to shorten this work but fears that older clients will not install an app. Barbara Olsen would be convinced if five of her clients used Slipsnap for a month without help.

Ralph Duda owns the accounting office Duda Partners in Cleveland with 200 clients. Ralph Duda already pays for LedgerPlus, which has a scanning module. Ralph Duda does not want a second app and another password. Ralph Duda would change his mind only if Slipsnap sent data straight to LedgerPlus.

## People who influence the purchase

Martin Banks runs a car repair shop in Dayton and is a client of Barbara Olsen at Olsen Ledger. Martin Banks keeps receipts in his glove box and hands them over once a month. Martin Banks thinks that photographing receipts is the work he pays Olsen Ledger for. Martin Banks would take photos if Olsen Ledger lowered his fee.

## Competitors and today's alternatives

LedgerPlus is an accounting program used by Duda Partners, among others. LedgerPlus has a paid module for scanning documents. LedgerPlus salespeople tell clients that one program is safer than several small apps.

## Media, experts and institutions

Eve Rutland runs the online group Accountants After Hours. Eve Rutland tests software for accounting offices and writes about its errors. After another app lost data, Eve Rutland tells members to ask about backups and where data is stored. Barbara Olsen reads posts by Eve Rutland before every purchase.

## Relations and disagreements

Barbara Olsen and Ralph Duda know each other from Accountants After Hours and disagree about small apps. Ralph Duda advises Barbara Olsen to buy LedgerPlus, and Barbara Olsen answers that LedgerPlus is too expensive for Olsen Ledger. Tom Wilkes from Papertrail Labs has asked Eve Rutland to test Slipsnap.
```

## Simulation prompt

```text
In March 2027 Papertrail Labs announces Slipsnap in online groups for accountants, at $25 a month per office. Explore how owners of small accounting offices in the United States, their clients, competitors and opinion leaders react over two weeks. Describe which objections appear and who raises them, which arguments change minds, who influences whom, and what remains unclear. Include people who do not care. Do not give sales forecasts or a share of buyers.
```

## Notes in the chat, not in the document

- **Assumptions:** the offices' clients have smartphones; the office pays, not its client; the competitor has a scanning module.
- **Sources:** product description and price from the user. No market data was checked.
- **The assumption that matters most:** that an office's client is willing to take photos. Ask real offices and their clients about this first.
