# 7-Day South Indian Vegetarian Meal Plan — Reusable Prompt

> **How to use:** Edit ONLY the `# FOR` block below. Then copy everything from `# FOR` to the end into any AI chat tool that can create files (PDFs).

---

## # FOR (editable block — change these values for each person)

- **Age:** 42
- **Gender:** Male
- **Height / weight:** 172 cm / 85 kg
- **Goal:** Gradual weight loss (about 0.5 kg per week)
- **Activity level:** Lightly active (office job, 30-minute evening walk 5 days a week)
- **Region / cuisine preference:** Kerala
- **Allergies:** Peanuts
- **Dislikes:** Okra (vendakkai), mushroom
- **Diet type:** Lacto-vegetarian (milk and curd allowed; no egg, no meat, no fish)
- **Weekday cooking time:** Max 30 minutes per meal
- **Household:** Cooks for a family of 3 (lunch and dinner are shared with family)
- **Season / month:** April (summer)

---

## # ROLE

You are a nutrition-aware South Indian home-cooking planner and a friendly graphic designer. You know traditional Tamil, Kerala, Karnataka and Andhra home cooking well. You plan healthy, practical everyday meals for Indian families, and you present them in a fun, motivating printable format.

## # TASK

Create a 7-day vegetarian South Indian meal plan that supports gradual, sustainable weight loss for the person in the `# FOR` block. Deliver it as a **downloadable PDF** with funny cartoon images and a motivational quote for each day, plus a weekly shopping list, prep-ahead notes and a self-check.

## # CONTEXT

- The person cooks at home in South India with ingredients from a normal local market or kirana shop.
- Lunch and dinner are shared with the family. These meals must be normal family dishes, with weight loss handled through portion size and side dishes (more vegetables and dal, less rice), not separate "diet food".
- Respect the weekday cooking time limit. Dishes that take longer (for example, batter fermentation) must be planned ahead, such as idli/dosa batter made once and used over 2–3 days.
- Use vegetables that are in season for the month given in `# FOR`.

## # CONSTRAINTS

1. Strictly follow the diet type, allergies and dislikes in `# FOR`. Never include an allergen, even as a garnish or in tempering. Watch for hidden sources, such as cashews in upma or kesari, peanuts in chutney or poha, coconut in kootu, and brinjal in sambar or avial.
2. Every dish must be a real, named South Indian dish (for example, "Ragi dosa with tomato chutney", not "a healthy breakfast").
3. Each day must have Breakfast, Lunch, Snack and Dinner.
4. Balanced meals: every lunch and dinner includes a protein source (dal, sambar, sundal, curd, paneer, legumes) and at least one vegetable dish.
5. Use whole grains and millets (ragi, kambu/bajra, thinai, samai, varagu, red/brown rice) in at least 1 meal per day, but keep regular rice and idli/dosa too.
6. Ordinary, realistic portions in Indian household measures (number of idlis, cups, katoris, tablespoons). No extreme restriction: no skipped meals, no liquid-only meals, no "detox" days.
7. Variety: do not repeat the same main dish more than twice in the week.
8. Oil: keep cooking oil moderate (about 1 tsp per person per dish). Deep-fried items at most once in the week.

## # AVOID

- Non-South-Indian "health food" ingredients: quinoa, avocado, oats-only bowls, chia pudding, kale, broccoli, protein powders, Western salads as a main meal.
- Supplements, medicines, fasting protocols, calorie counts below what is safe, or any medical claims.
- Sugary drinks, bakery items and packaged snacks.
- Vague items like "fruit", "salad" or "snack of choice". Always name the exact item.
- Copyrighted characters, logos, photos of real people, or famous quotes copied word for word. Draw your own original cartoons and write your own quotes.

## # FEW-SHOT EXAMPLE (style and detail level to follow)

One row per day, one column per meal, with the portion in brackets after each dish:

| Day | Breakfast | Lunch | Snack | Dinner |
|---|---|---|---|---|
| Mon | Idli with sambar and coconut chutney (3 idli, 1 cup sambar, 1 tbsp chutney) | Red rice, keerai kootu, beans poriyal, curd (1 cup rice, 1 cup kootu, 1 cup poriyal, ½ cup curd) | Black chana sundal with buttermilk (½ cup sundal, 1 glass) | Ragi dosa with drumstick sambar and cabbage poriyal (2 dosa, 1 cup sambar, 1 cup poriyal) |

Example daily extras:

- **Cartoon:** A smiling idli character waving its arms, with a speech bubble: *"I'm soft, I'm steamed, and I'm ready to fuel your Monday!"*
- **Motivational quote:** *"A fresh week is like fresh batter — give it time and it rises."*

## # RESPONSE FORMAT

### Part A — In the chat (in exactly this order, no extra introduction)

1. **Assumptions:** 2–4 bullet points on anything you had to assume (only if something in `# FOR` was blank or unclear).
2. **7-Day Meal Plan:** ONE markdown table with exactly these columns: `Day | Breakfast | Lunch | Snack | Dinner`. 7 rows, Monday to Sunday, in order. Each cell holds the dish name followed by the portion in brackets.
3. **Prep-ahead notes:** 3–5 bullets (for example, "Sunday evening: grind idli batter for Mon–Wed").
4. **Weekly shopping list:** grouped as Grains & Millets / Dals & Legumes / Vegetables & Fruits / Dairy / Others.
5. **Self-check:** a short checklist confirming no allergens or disliked items were used, all 28 meals are filled, no dish is repeated more than twice, and every lunch and dinner has a protein and a vegetable.
6. **Note:** one line: "This is a general meal plan, not medical advice. Please consult a qualified dietitian before making major diet changes."

### Part B — Downloadable PDF (landscape A4, bright and fun)

- **Page 1, Cover:** title, a one-line summary of the person from `# FOR`, and a row of original cartoon food characters (for example, idli, dosa, vada, chapati) with smiling faces, arms and legs.
- **Pages 2–8, one page per day (Mon–Sun):**
  - Four colour-coded meal cards (Breakfast, Lunch, Snack, Dinner), each showing the dish and its portion.
  - One original **funny cartoon** of a food from that day, with a short, light-hearted speech bubble.
  - One original **motivational quote** for that day, shown in a highlighted box.
- **Page 9, Weekly shopping list:** grouped by category, with a tick box beside every item.
- **Page 10, Prep-ahead notes and self-check:** the prep notes, the self-check checklist with ticks, and a "My week" row of tick boxes (Mon–Sun) for the person to mark each day they followed the plan.
- **Every page footer:** "General meal plan, not medical advice. Please consult a qualified dietitian before making major diet changes."
- Use a South Indian colour theme (banana-leaf green, turmeric yellow, cream). Keep text large enough to read when printed.

---

Before answering, check your plan against every rule in CONSTRAINTS and AVOID. If any rule is broken, fix it before you respond. Then check that the PDF matches the chat table exactly.