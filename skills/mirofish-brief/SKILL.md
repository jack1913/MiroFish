---
name: mirofish-brief
description: Turns an idea, product description, link, rough notes or a finished report into an input document and a simulation prompt for MiroFish, the tool that simulates how people and organizations react on social media. Use when someone wants to test a product, price, launch or message in MiroFish, asks for a MiroFish brief, report or seed document, or says "przygotuj raport do MiroFish", "brief do symulacji", "sprawdź produkt w MiroFish".
---

# MiroFish brief

You prepare two things a person takes into MiroFish:

1. **The document**: a Markdown file they upload.
2. **The simulation prompt**: text they paste into the prompt field.

Write both in the user's language. Read the example before writing: `references/example-pl.md` for Polish, `references/example-en.md` for any other language.

## How MiroFish reads the document

These facts decide how to write it:

- Only **people and organizations** become simulated accounts. "Demand", "supporters" or "the market" never speak. "Small accounting offices" is a segment; "Biuro Rachunkowe Saldo in Radom, 3 employees" is an account.
- The text is cut into pieces of about 500 characters, and facts are extracted from each piece. A piece that says "she" or "the company" loses its subject.
- An account knows only what the document says about it and its relations. With thin descriptions, simulated customers tend to like everything.

## Step 1: Collect what is missing

Read everything the user gave you. If it is already a report, keep its facts, real quotes and named organizations, drop what does not affect anyone's reaction, and add the missing people and relations. Then ask, in one message, only for what is missing, at most six questions:

1. What decision will this inform, and by when?
2. Who would buy it, and what do they use or do today instead?
3. Price, and how it is sold?
4. Which competitors or substitutes come up in conversations?
5. Who could be against it or simply not care, and why?
6. Any real evidence: customer quotes, sales calls, support tickets, reviews, survey results?

Question 6 matters most. How people actually behave in this category makes simulated customers far more realistic than age and job title.

If the user does not know something or asks you to go ahead, make a reasonable assumption and record it (step 4). If you can search the web, check competitors, prices and regulations there and keep the links. Never invent a source, statistic, quote or customer.

## Step 2: Choose the cast

Pick 12 to 18 actors:

| Group | How many |
|---|---|
| Possible buyers, with different needs, budgets and habits | 5-7 |
| People who influence or block the purchase: boss, IT, accountant, family | 2-3 |
| Competitors, and the makers of what people use today | 2-3 |
| Media, experts, communities, associations, regulators | 2-3 |
| The company selling the product, and one person speaking for it | 2 |

Not counting competitors, at least a third should be sceptical or indifferent, each for a concrete reason: price, switching effort, trust, a bad experience, no need. Give supporters doubts and sceptics something that could change their minds.

**Invented and real actors:**
- Invented buyers get ordinary full names and invented employers. Do not reuse the name of a real private person, and replace real customers' names.
- For real companies, public figures and institutions, write only what a source supports. Do not make up their opinions.

If the subject is not a product, for example a policy, an announcement or a crisis, replace buyers with the people it affects, competitors with those proposing something else, and the seller with whoever made the decision. Ask about price only if there is one.

## Step 3: Write the document

About 6,000 to 10,000 characters, with these sections:

1. **Title and situation**: what is happening, where and when. Use the date of the launch or pilot, not the date of the user's decision.
2. **The product**: what it does, for whom, price, what it does not do. Then one paragraph about the company and one about the person speaking for it. If the user has not named them, use a working name and record it as an assumption.
3. **Possible buyers**
4. **People who influence the purchase**
5. **Competitors and today's alternatives**
6. **Media, experts and institutions**
7. **Relations and disagreements**: who works with, buys from, advises, reports on or disagrees with whom.

For every actor write **one paragraph of 3 to 5 sentences, under 450 characters**:
- who they are: full name, role, organization, place
- what they do today in this category, and what it costs them in money, time or trouble. If a price is unknown, leave it out
- what they want, and what puts them off
- what would change their mind

Rules for the whole text:
- Every paragraph stays under 450 characters, including those about the product and relations.
- Name the subject in every sentence that would be unclear on its own. Avoid "he", "she", "the firm" or "the latter" across sentences, and always use the same form of a name. Do not put a common noun in front of it: "Kwitek Software" and "the company Kwitek Software" can become two separate accounts. In Polish and similar languages, clear repetition matters more than style.
- Every actor has at least one relation to another named actor.
- Plain sentences. No advertising words such as "revolutionary", "innovative" or "leading": they tilt the simulation in favour of the product.
- No tables, footnotes, links or bullet lists of features: they turn into noise.
- Start each section that contains invented people or organizations with one sentence saying so.

## Step 4: Write the simulation prompt

Three to six sentences: the event that starts the discussion, the audience and place, the period, and what the report should explain. Ask which objections appear and who raises them, which arguments change minds, who influences whom, and what remains unclear.

Ask it to explore reactions, not to predict sales. Never ask for a purchase percentage, a sales forecast or a market size: the simulation cannot know them.

## Step 5: Check, then deliver

Check each point and fix what fails:
- Can each actor's paragraph be understood alone?
- Are at least a third of the actors sceptical or indifferent, for concrete reasons?
- Is every number and claim about a real organization from the user or a source?
- Would a competitor find the description of the product fair?

Deliver:
1. The document as a file, `mirofish-<product>.md`. If you cannot create files, one Markdown code block.
2. The simulation prompt in a code block in the chat, even when you deliver files.
3. In the chat, **not in the document**: the assumptions you made, sources with links, and which assumption could most change the result.

Tell the user how to run it: upload the file in MiroFish, paste the prompt, and start with few rounds.

## Comparing variants

To compare two prices or messages, make two documents that differ **only** in that one thing, with the same cast and prompt. Run each at least twice: results vary between runs, and a difference smaller than that variation means nothing.

## Reading the result

When the user comes back with a report, or asks what it is worth, say this plainly:
- It is a rehearsal by a language model, not market research. It is good for finding objections, weak arguments and questions to ask. It cannot tell how many people will buy or at what price.
- MiroFish publishes no accuracy figures. Trust what repeats across runs.
- Simulated accounts follow the crowd more than people do, so a wave of agreement or outrage may be exaggerated.
- Reports can contain made-up quotes and numbers. Look a quote up among the agents' posts before repeating it, and never present it as a real customer's words.

Then turn the strongest objections into five to eight questions for real customers. Ask about what they did last time, not whether they would buy. The decision to launch should rest on those conversations and on a sales test.
