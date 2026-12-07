# Benchmark Pedagógico GET 3 — Revisión Docente (`hw_gen_v1.0`)

> **USO INTERNO DOCENTE:** Las bandas `Support / Core / Plus` y las respuestas correctas
> mostradas en este informe nunca son visibles para alumnos ni familias.

## 1. Resumen Ejecutivo de Calidad

| Métrica | Resultado | Objetivo `HW-QA-01` | Estado |
| :--- | ---: | ---: | :--- |
| Veredicto global (`automated_baseline`) | **APROBADO** | Aprobado | PASS |
| Packs generados / Ejercicios totales | 9 / 63 | 9 packs (3 semanas × 3 bandas) | OK |
| Tasa aprobable sin edición | **100.0%** (63/63) | ≥ 90% | PASS |
| Tasa de errores pedagógicos | **0.0%** (0/63) | < 5% | PASS |
| Coste medio real por pack (EUR / USD) | €0.000000 / $0.000000 | Trazable (`BE-14`) | OK |
| Coste proyectado `gemini-3.5-flash` | €0.000986 / pack | Bajo coste | OK |
| Latencia media por pack | 26.85 ms | < 12 000 ms | PASS |

## 2. Diferenciación por Banda (`Support` / `Core` / `Plus`)

| Banda | Packs | Ejercicios | Arquetipos | Escritura libre | Huecos Movers Part 5 | Media opciones MC | Aprobación |
| :--- | ---: | ---: | :--- | ---: | ---: | ---: | ---: |
| `SUPPORT` | 3 | 21 | bucket_sort, dialogue_response, fill_blank_bank, multiple_choice, short_text_cloze | 0 | 0 | 3.00 | 100.0% |
| `CORE` | 3 | 21 | bucket_sort, dialogue_response, fill_blank_bank, multiple_choice, short_text_cloze, word_unscramble | 0 | 4 | 3.00 | 100.0% |
| `PLUS` | 3 | 21 | bucket_sort, dialogue_response, fill_blank_bank, multiple_choice, short_text_cloze, word_unscramble | 1 | 4 | 3.00 | 100.0% |

## 3. Lote de Calibración por Semana y Banda

### Semana A — Shop Talk (GET3-U2 + GET3-BM1)
*Food & containers, there is/are + some/any, polite shop requests & offers, Cambridge A1 Movers Part 2 dialogues, and British numbers 100-1,000.*

#### Banda `SUPPORT` — `GET 3 — Daily Practice` (7 ejercicios · ~8 min · Aprobación: 100.0%)

- **ex-1** | `multiple_choice` | `GET3-U5-GRAM-CAN-ABILITY` | Estado: `approved`
  - **Enunciado:** Choose the right sentence.
  - A) My brother can sing well. **(Correcta)**
  - B) My brother can to sing well.
  - C) My brother cans sing well.
  - **Pista:** After 'can', we never add 'to' or '-s'!
  - **Refuerzo positivo:** Brilliant work! You spotted the right English form.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-2** | `bucket_sort` | `GET3-U2-VOCAB-FOOD-CONTAINERS` | Estado: `approved`
  - **Enunciado:** Sort the picnic food into Sweet or Savoury!
  - **Caja A:** Sweet (tastes like sugar) | **Caja B:** Savoury (tastes like salt)
    - `cupcakes` → **Caja A**
    - `crisps` → **Caja B**
    - `jam` → **Caja A**
    - `cheese` → **Caja B**
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Well done! That sounds just like natural British English.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-3** | `bucket_sort` | `GET3-U2-GRAM-THERE-SOME-ANY` | Estado: `approved`
  - **Enunciado:** Sort these picnic foods into Countable (we can count 1, 2, 3) or Uncountable.
  - **Caja A:** Countable (apples, sandwiches) | **Caja B:** Uncountable (milk, cheese)
    - `sandwich` → **Caja A**
    - `juice` → **Caja B**
    - `tomatoes` → **Caja A**
    - `jam` → **Caja B**
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Super effort! Keep going!
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-4** | `fill_blank_bank` | `GET3-U1-VOCAB-SUBJECTS` | Estado: `approved`
  - **Enunciado:** Complete the timetable sentence.
  - **Frase:** `I have P.E. ___ Wednesday.`
  - **Banco de palabras:** on, in, at | `allow_free_typing=False`
  - **Respuestas aceptadas:** on
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Lovely job! You remembered what we practised in class.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-5** | `short_text_cloze` | `GET3-U2-RW-SHOPPING-PICNIC` | Estado: `approved`
  - **Enunciado:** Complete the picnic basket note.
  - **Texto con huecos:** In our picnic basket, there is a [1] of jam and there [2] four sandwiches. Sorry, there isn't [3] lemonade today!
    - Hueco `[1]` (Opciones: jar, packet, can) → **jar**
    - Hueco `[2]` (Opciones: are, is, isn't) → **are**
    - Hueco `[3]` (Opciones: any, some, a) → **any**
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Fantastic! You nailed that challenge.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-6** | `bucket_sort` | `GET3-BM1-REQUESTS-OFFERS` | Estado: `approved`
  - **Enunciado:** Is the speaker ASKING for something (Request) or GIVING help (Offer)?
  - **Caja A:** Request (I want something) | **Caja B:** Offer (I give help)
    - `Can I have a bottle of water, please?` → **Caja A**
    - `Can I carry that heavy box for you?` → **Caja B**
    - `Can you pass me the juice, please?` → **Caja A**
    - `Can I get you a drink?` → **Caja B**
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Great thinking! You are getting stronger every day.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-7** | `dialogue_response` | `GET3-BM1-MOVERS-DIALOGUE` | Estado: `approved`
  - **Enunciado:** Read what the shopkeeper says and choose the best answer.
  - **Shopkeeper:** *"Hello! Can I help you?"*
  - A) Yes, I can.
  - B) Yes, please. **(Correcta)**
  - C) Yes, I do.
  - **Pista:** The shopkeeper is offering to help you!
  - **Refuerzo positivo:** Spot on! Wonderful accuracy.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`

#### Banda `CORE` — `GET 3 — Daily Practice` (7 ejercicios · ~8 min · Aprobación: 100.0%)

- **ex-1** | `word_unscramble` | `GET3-U5-GRAM-CAN-ABILITY` | Estado: `approved`
  - **Enunciado:** Make a question about a hobby.
  - **Fichas desordenadas:** play | she | Can | chess?
  - **Frases aceptadas:** Can she play chess?
  - **Pista:** Remember the rule we practised in class and check the sentence carefully.
  - **Refuerzo positivo:** Brilliant work! You spotted the right English form.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-2** | `multiple_choice` | `GET3-U2-VOCAB-FOOD-CONTAINERS` | Estado: `approved`
  - **Enunciado:** Choose the best phrase for the picnic basket.
  - A) a packet of crisps **(Correcta)**
  - B) a bottle of crisps
  - C) a glass of crisps
  - **Pista:** Crisps come in a bag or a ___!
  - **Refuerzo positivo:** Well done! That sounds just like natural British English.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-3** | `bucket_sort` | `GET3-U2-GRAM-THERE-SOME-ANY` | Estado: `approved`
  - **Enunciado:** Sort these picnic foods into Countable (we can count 1, 2, 3) or Uncountable.
  - **Caja A:** Countable (apples, sandwiches) | **Caja B:** Uncountable (milk, cheese)
    - `sandwich` → **Caja A**
    - `juice` → **Caja B**
    - `tomatoes` → **Caja A**
    - `jam` → **Caja B**
  - **Pista:** Remember the rule we practised in class and check the sentence carefully.
  - **Refuerzo positivo:** Super effort! Keep going!
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-4** | `multiple_choice` | `GET3-U1-VOCAB-SUBJECTS` | Estado: `approved`
  - **Enunciado:** We do experiments and learn about plants in ___.
  - A) Science **(Correcta)**
  - B) Music
  - C) P.E.
  - **Pista:** Think about the class where you do experiments!
  - **Refuerzo positivo:** Lovely job! You remembered what we practised in class.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-5** | `short_text_cloze` | `GET3-U2-RW-SHOPPING-PICNIC` | Estado: `approved`
  - **Enunciado:** Complete the picnic basket note.
  - **Texto con huecos:** In our picnic basket, there is a [1] of jam and there [2] four sandwiches. Sorry, there isn't [3] lemonade today!
    - Hueco `[1]` (Opciones: jar, packet, can) → **jar**
    - Hueco `[2]` (Opciones: are, is, isn't) → **are**
    - Hueco `[3]` (Opciones: any, some, a) → **any**
  - **Pista:** Remember the rule we practised in class and check the sentence carefully.
  - **Refuerzo positivo:** Fantastic! You nailed that challenge.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-6** | `word_unscramble` | `GET3-BM1-REQUESTS-OFFERS` | Estado: `approved`
  - **Enunciado:** Ask politely for crisps at the picnic stall.
  - **Fichas desordenadas:** a packet of | have | please? | Can I | crisps,
  - **Frases aceptadas:** Can I have a packet of crisps, please?
  - **Pista:** Remember the rule we practised in class and check the sentence carefully.
  - **Refuerzo positivo:** Great thinking! You are getting stronger every day.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-7** | `dialogue_response` | `GET3-BM1-MOVERS-DIALOGUE` | Estado: `approved`
  - **Enunciado:** Read what the shopkeeper says and choose the best answer.
  - **Shopkeeper:** *"Hello! Can I help you?"*
  - A) Yes, I can.
  - B) Yes, please. **(Correcta)**
  - C) Yes, I do.
  - **Pista:** The shopkeeper is offering to help you!
  - **Refuerzo positivo:** Spot on! Wonderful accuracy.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`

#### Banda `PLUS` — `GET 3 — Daily Practice` (7 ejercicios · ~8 min · Aprobación: 100.0%)

- **ex-1** | `word_unscramble` | `GET3-U5-GRAM-CAN-ABILITY` | Estado: `approved`
  - **Enunciado:** Make a question about a hobby.
  - **Fichas desordenadas:** play | she | Can | chess?
  - **Frases aceptadas:** Can she play chess?
  - **Pista:** Check both the meaning and the exact grammar pattern before you confirm.
  - **Refuerzo positivo:** Brilliant work! You spotted the right English form.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-2** | `multiple_choice` | `GET3-U2-VOCAB-FOOD-CONTAINERS` | Estado: `approved`
  - **Enunciado:** Choose the best phrase for the picnic basket.
  - A) a packet of crisps **(Correcta)**
  - B) a bottle of crisps
  - C) a glass of crisps
  - **Pista:** Crisps come in a bag or a ___!
  - **Refuerzo positivo:** Well done! That sounds just like natural British English.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-3** | `bucket_sort` | `GET3-U2-GRAM-THERE-SOME-ANY` | Estado: `approved`
  - **Enunciado:** Sort these picnic foods into Countable (we can count 1, 2, 3) or Uncountable.
  - **Caja A:** Countable (apples, sandwiches) | **Caja B:** Uncountable (milk, cheese)
    - `sandwich` → **Caja A**
    - `juice` → **Caja B**
    - `tomatoes` → **Caja A**
    - `jam` → **Caja B**
  - **Pista:** Check both the meaning and the exact grammar pattern before you confirm.
  - **Refuerzo positivo:** Super effort! Keep going!
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-4** | `multiple_choice` | `GET3-U1-VOCAB-SUBJECTS` | Estado: `approved`
  - **Enunciado:** We do experiments and learn about plants in ___.
  - A) Science **(Correcta)**
  - B) Music
  - C) P.E.
  - **Pista:** Think about the class where you do experiments!
  - **Refuerzo positivo:** Lovely job! You remembered what we practised in class.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-5** | `short_text_cloze` | `GET3-U2-RW-SHOPPING-PICNIC` | Estado: `approved`
  - **Enunciado:** Complete the picnic basket note.
  - **Texto con huecos:** In our picnic basket, there is a [1] of jam and there [2] four sandwiches. Sorry, there isn't [3] lemonade today!
    - Hueco `[1]` (Opciones: jar, packet, can) → **jar**
    - Hueco `[2]` (Opciones: are, is, isn't) → **are**
    - Hueco `[3]` (Opciones: any, some, a) → **any**
  - **Pista:** Check both the meaning and the exact grammar pattern before you confirm.
  - **Refuerzo positivo:** Fantastic! You nailed that challenge.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-6** | `word_unscramble` | `GET3-BM1-REQUESTS-OFFERS` | Estado: `approved`
  - **Enunciado:** Ask politely for crisps at the picnic stall.
  - **Fichas desordenadas:** a packet of | have | please? | Can I | crisps,
  - **Frases aceptadas:** Can I have a packet of crisps, please?
  - **Pista:** Check both the meaning and the exact grammar pattern before you confirm.
  - **Refuerzo positivo:** Great thinking! You are getting stronger every day.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-7** | `dialogue_response` | `GET3-BM1-MOVERS-DIALOGUE` | Estado: `approved`
  - **Enunciado:** Choose the best response at the picnic stall.
  - **Shopkeeper:** *"That bag is heavy. Can I carry it for you?"*
  - A) Sorry, I can't.
  - B) It's OK, my dad can help me. **(Correcta)**
  - C) Yes, you have.
  - **Pista:** Which reply answers an offer of help politely?
  - **Refuerzo positivo:** Spot on! Wonderful accuracy.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`

### Semana B — Jobs and Duties (GET3-U4 + GET3-BM2)
*Jobs vocabulary, have to / has to duties, mustn't vs don't have to, Why/Because job definitions, and At the Doctor advice.*

#### Banda `SUPPORT` — `GET 3 — Daily Practice` (7 ejercicios · ~8 min · Aprobación: 100.0%)

- **ex-1** | `fill_blank_bank` | `GET3-U1-GRAM-FREQ` | Estado: `approved`
  - **Enunciado:** Look at the ticks and choose the right word: (✗)
  - **Frase:** `We ___ play video games during the week.`
  - **Banco de palabras:** always, often, sometimes, never | `allow_free_typing=False`
  - **Respuestas aceptadas:** never
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Brilliant work! You spotted the right English form.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-2** | `multiple_choice` | `GET3-U4-VOCAB-JOBS` | Estado: `approved`
  - **Enunciado:** This person helps animals when they are ill. Who is it?
  - A) a vet **(Correcta)**
  - B) a dentist
  - C) a pilot
  - **Pista:** Think of an animal doctor!
  - **Refuerzo positivo:** Well done! That sounds just like natural British English.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-3** | `bucket_sort` | `GET3-U4-GRAM-NOW-OR-ALWAYS` | Estado: `approved`
  - **Enunciado:** Is the sentence about NOW or ALWAYS?
  - **Caja A:** NOW (happening right now) | **Caja B:** ALWAYS (a routine)
    - `The firefighter is climbing a ladder now.` → **Caja A**
    - `She always wears a uniform at work.` → **Caja B**
    - `Look! The chef is making pizza.` → **Caja A**
    - `We have Science twice a week.` → **Caja B**
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Super effort! Keep going!
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-4** | `bucket_sort` | `GET3-BM1-REQUESTS-OFFERS` | Estado: `approved`
  - **Enunciado:** Is the speaker ASKING for something (Request) or GIVING help (Offer)?
  - **Caja A:** Request (I want something) | **Caja B:** Offer (I give help)
    - `Can I have a bottle of water, please?` → **Caja A**
    - `Can I carry that heavy box for you?` → **Caja B**
    - `Can you pass me the juice, please?` → **Caja A**
    - `Can I get you a drink?` → **Caja B**
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Lovely job! You remembered what we practised in class.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-5** | `bucket_sort` | `GET3-U4-GRAM-MUST-RULES` | Estado: `approved`
  - **Enunciado:** Classroom rules! Sort each action into MUST or MUSTN'T.
  - **Caja A:** You MUST... | **Caja B:** You MUSTN'T...
    - `raise your hand` → **Caja A**
    - `shout loudly` → **Caja B**
    - `listen to the teacher` → **Caja A**
    - `ignore the teacher` → **Caja B**
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Fantastic! You nailed that challenge.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-6** | `fill_blank_bank` | `GET3-BM2-HAVE-TO-DUTIES` | Estado: `approved`
  - **Enunciado:** Remember: positive 'he/she' uses HAS to!
  - **Frase:** `A firefighter ___ put out fires.`
  - **Banco de palabras:** has to, have to, having to | `allow_free_typing=False`
  - **Respuestas aceptadas:** has to
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Great thinking! You are getting stronger every day.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-7** | `bucket_sort` | `GET3-BM2-MUSTNT-VS-DONT-HAVE-TO` | Estado: `approved`
  - **Enunciado:** Use the test question: 'Can I do it if I want?' Sort into NOT ALLOWED (mustn't) or NOT NECESSARY (don't have to).
  - **Caja A:** NOT ALLOWED (mustn't) | **Caja B:** NOT NECESSARY (don't have to)
    - `eat in the swimming pool` → **Caja A**
    - `go to school on Saturday` → **Caja B**
    - `shout in the hospital` → **Caja A**
    - `bring a pen (I've got lots!)` → **Caja B**
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Spot on! Wonderful accuracy.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`

#### Banda `CORE` — `GET 3 — Daily Practice` (7 ejercicios · ~8 min · Aprobación: 100.0%)

- **ex-1** | `word_unscramble` | `GET3-U1-GRAM-FREQ` | Estado: `approved`
  - **Enunciado:** Put the words in the right order.
  - **Fichas desordenadas:** never | clean | the kitchen. | They
  - **Frases aceptadas:** They never clean the kitchen.
  - **Pista:** Remember the rule we practised in class and check the sentence carefully.
  - **Refuerzo positivo:** Brilliant work! You spotted the right English form.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-2** | `multiple_choice` | `GET3-U4-VOCAB-JOBS` | Estado: `approved`
  - **Enunciado:** This person helps animals when they are ill. Who is it?
  - A) a vet **(Correcta)**
  - B) a dentist
  - C) a pilot
  - **Pista:** Think of an animal doctor!
  - **Refuerzo positivo:** Well done! That sounds just like natural British English.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-3** | `fill_blank_bank` | `GET3-U4-GRAM-NOW-OR-ALWAYS` | Estado: `approved`
  - **Enunciado:** Look at the clue word 'now' and complete the sentence.
  - **Frase:** `Look! The vet ___ a little puppy now.`
  - **Banco de palabras:** is helping, helps, helping | `allow_free_typing=False`
  - **Respuestas aceptadas:** is helping
  - **Pista:** Remember the rule we practised in class and check the sentence carefully.
  - **Refuerzo positivo:** Super effort! Keep going!
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-4** | `word_unscramble` | `GET3-BM1-REQUESTS-OFFERS` | Estado: `approved`
  - **Enunciado:** Ask politely for crisps at the picnic stall.
  - **Fichas desordenadas:** a packet of | have | please? | Can I | crisps,
  - **Frases aceptadas:** Can I have a packet of crisps, please?
  - **Pista:** Remember the rule we practised in class and check the sentence carefully.
  - **Refuerzo positivo:** Lovely job! You remembered what we practised in class.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-5** | `bucket_sort` | `GET3-U4-GRAM-MUST-RULES` | Estado: `approved`
  - **Enunciado:** Classroom rules! Sort each action into MUST or MUSTN'T.
  - **Caja A:** You MUST... | **Caja B:** You MUSTN'T...
    - `raise your hand` → **Caja A**
    - `shout loudly` → **Caja B**
    - `listen to the teacher` → **Caja A**
    - `ignore the teacher` → **Caja B**
  - **Pista:** Remember the rule we practised in class and check the sentence carefully.
  - **Refuerzo positivo:** Fantastic! You nailed that challenge.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-6** | `multiple_choice` | `GET3-BM2-HAVE-TO-DUTIES` | Estado: `approved`
  - **Enunciado:** Choose the correct question.
  - A) Does a pilot have to wear a uniform? **(Correcta)**
  - B) Does a pilot has to wear a uniform?
  - C) Do a pilot have to wear a uniform?
  - **Pista:** In questions with 'Does', the verb goes back to 'have'!
  - **Refuerzo positivo:** Great thinking! You are getting stronger every day.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-7** | `multiple_choice` | `GET3-BM2-MUSTNT-VS-DONT-HAVE-TO` | Estado: `approved`
  - **Enunciado:** Choose the right words: 'A cook ___ fly a plane.'
  - A) doesn't have to **(Correcta)**
  - B) mustn't
  - C) don't have to
  - **Pista:** It isn't forbidden — it's just not part of a cook's job! And 'a cook' is he/she.
  - **Refuerzo positivo:** Spot on! Wonderful accuracy.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`

#### Banda `PLUS` — `GET 3 — Daily Practice` (7 ejercicios · ~8 min · Aprobación: 100.0%)

- **ex-1** | `word_unscramble` | `GET3-U1-GRAM-FREQ` | Estado: `approved`
  - **Enunciado:** Put the words in the right order.
  - **Fichas desordenadas:** never | clean | the kitchen. | They
  - **Frases aceptadas:** They never clean the kitchen.
  - **Pista:** Check both the meaning and the exact grammar pattern before you confirm.
  - **Refuerzo positivo:** Brilliant work! You spotted the right English form.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-2** | `multiple_choice` | `GET3-U4-VOCAB-JOBS` | Estado: `approved`
  - **Enunciado:** This person helps animals when they are ill. Who is it?
  - A) a vet **(Correcta)**
  - B) a dentist
  - C) a pilot
  - **Pista:** Think of an animal doctor!
  - **Refuerzo positivo:** Well done! That sounds just like natural British English.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-3** | `fill_blank_bank` | `GET3-U4-GRAM-NOW-OR-ALWAYS` | Estado: `approved`
  - **Enunciado:** Look at the clue word 'now' and complete the sentence.
  - **Frase:** `Look! The vet ___ a little puppy now.`
  - **Banco de palabras:** is helping, helps, helping | `allow_free_typing=False`
  - **Respuestas aceptadas:** is helping
  - **Pista:** Check both the meaning and the exact grammar pattern before you confirm.
  - **Refuerzo positivo:** Super effort! Keep going!
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-4** | `word_unscramble` | `GET3-BM1-REQUESTS-OFFERS` | Estado: `approved`
  - **Enunciado:** Ask politely for crisps at the picnic stall.
  - **Fichas desordenadas:** a packet of | have | please? | Can I | crisps,
  - **Frases aceptadas:** Can I have a packet of crisps, please?
  - **Pista:** Check both the meaning and the exact grammar pattern before you confirm.
  - **Refuerzo positivo:** Lovely job! You remembered what we practised in class.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-5** | `bucket_sort` | `GET3-U4-GRAM-MUST-RULES` | Estado: `approved`
  - **Enunciado:** Classroom rules! Sort each action into MUST or MUSTN'T.
  - **Caja A:** You MUST... | **Caja B:** You MUSTN'T...
    - `raise your hand` → **Caja A**
    - `shout loudly` → **Caja B**
    - `listen to the teacher` → **Caja A**
    - `ignore the teacher` → **Caja B**
  - **Pista:** Check both the meaning and the exact grammar pattern before you confirm.
  - **Refuerzo positivo:** Fantastic! You nailed that challenge.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-6** | `multiple_choice` | `GET3-BM2-HAVE-TO-DUTIES` | Estado: `approved`
  - **Enunciado:** Choose the correct question.
  - A) Does a pilot have to wear a uniform? **(Correcta)**
  - B) Does a pilot has to wear a uniform?
  - C) Do a pilot have to wear a uniform?
  - **Pista:** In questions with 'Does', the verb goes back to 'have'!
  - **Refuerzo positivo:** Great thinking! You are getting stronger every day.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-7** | `multiple_choice` | `GET3-BM2-MUSTNT-VS-DONT-HAVE-TO` | Estado: `approved`
  - **Enunciado:** Choose the right words: 'A cook ___ fly a plane.'
  - A) doesn't have to **(Correcta)**
  - B) mustn't
  - C) don't have to
  - **Pista:** It isn't forbidden — it's just not part of a cook's job! And 'a cook' is he/she.
  - **Refuerzo positivo:** Spot on! Wonderful accuracy.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`

### Semana C — Story Time & Movers Part 5 (GET3-BM4)
*Past simple regular spelling (-ed/-ied/doubled), irregular past heroes, story connectors + had to, and Cambridge A1 Movers Part 5 (1-3 word answers).*

#### Banda `SUPPORT` — `GET 3 — Daily Practice` (7 ejercicios · ~8 min · Aprobación: 100.0%)

- **ex-1** | `multiple_choice` | `GET3-U7-GRAM-PAST-REGULAR` | Estado: `approved`
  - **Enunciado:** Choose the correct negative sentence in the past.
  - A) She didn't visit the museum yesterday. **(Correcta)**
  - B) She didn't visited the museum yesterday.
  - C) She not visited the museum yesterday.
  - **Pista:** After 'didn't', drop the '-ed'!
  - **Refuerzo positivo:** Brilliant work! You spotted the right English form.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-2** | `bucket_sort` | `GET3-BM4-REGULAR-SPELLING` | Estado: `approved`
  - **Enunciado:** Sort each verb into its Past Simple spelling box!
  - **Caja A:** y -> ied (carried) | **Caja B:** double consonant + ed (stopped)
    - `cry -> cried` → **Caja A**
    - `drop -> dropped` → **Caja B**
    - `tidy -> tidied` → **Caja A**
    - `stop -> stopped` → **Caja B**
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Well done! That sounds just like natural British English.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-3** | `fill_blank_bank` | `GET3-BM4-CONNECTORS-HAD-TO` | Estado: `approved`
  - **Enunciado:** Talk about yesterday using the past of 'have to'.
  - **Frase:** `Yesterday, I ___ clean the kitchen after the party.`
  - **Banco de palabras:** had to, have to, has to | `allow_free_typing=False`
  - **Respuestas aceptadas:** had to
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Super effort! Keep going!
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-4** | `multiple_choice` | `GET3-BM3-ADJ-COMP-CLOZE` | Estado: `approved`
  - **Enunciado:** Fix the mistake! Which sentence is right?
  - A) A shark is more dangerous than a dolphin. **(Correcta)**
  - B) A shark is dangerouser than a dolphin.
  - C) A lion is more strong than a monkey.
  - **Pista:** Long word (dangerous) -> 'more dangerous'. Short word (strong) -> 'stronger'!
  - **Refuerzo positivo:** Lovely job! You remembered what we practised in class.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-5** | `multiple_choice` | `GET3-BM4-IRREGULAR-HEROES` | Estado: `approved`
  - **Enunciado:** Sam ran after Spot, but he ___ and hurt his knee.
  - A) fell **(Correcta)**
  - B) falled
  - C) fall
  - **Pista:** 'Fall' is an irregular verb!
  - **Refuerzo positivo:** Fantastic! You nailed that challenge.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-6** | `short_text_cloze` | `GET3-BM4-MOVERS-PART5-STORY` | Estado: `approved`
  - **Enunciado:** Read the short story and complete the gaps (Movers Part 5 story completion (1-3 words) & Past Simple narration).
  - **Texto con huecos:** On Tuesday morning, the class practised Movers Part 5 story completion [1] the classroom. Everyone felt [2] after finishing the game.
    - Hueco `[1]` (Opciones: in, on, under) → **in**
    - Hueco `[2]` (Opciones: happy, hungry, sleepy) → **happy**
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Great thinking! You are getting stronger every day.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-7** | `fill_blank_bank` | `GET3-BM4-REGULAR-SPELLING` | Estado: `approved`
  - **Enunciado:** Write the Past Simple of CARRY.
  - **Frase:** `A Roman boy ___ water from the river.`
  - **Banco de palabras:** carried, carryed, caried | `allow_free_typing=False`
  - **Respuestas aceptadas:** carried
  - **Pista:** Take your time! Look closely at the clue words and try the best match.
  - **Refuerzo positivo:** Spot on! Wonderful accuracy.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`

#### Banda `CORE` — `GET 3 — Daily Practice` (7 ejercicios · ~8 min · Aprobación: 100.0%)

- **ex-1** | `multiple_choice` | `GET3-U7-GRAM-PAST-REGULAR` | Estado: `approved`
  - **Enunciado:** Choose the correct negative sentence in the past.
  - A) She didn't visit the museum yesterday. **(Correcta)**
  - B) She didn't visited the museum yesterday.
  - C) She not visited the museum yesterday.
  - **Pista:** After 'didn't', drop the '-ed'!
  - **Refuerzo positivo:** Brilliant work! You spotted the right English form.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-2** | `bucket_sort` | `GET3-BM4-REGULAR-SPELLING` | Estado: `approved`
  - **Enunciado:** Sort each verb into its Past Simple spelling box!
  - **Caja A:** y -> ied (carried) | **Caja B:** double consonant + ed (stopped)
    - `cry -> cried` → **Caja A**
    - `drop -> dropped` → **Caja B**
    - `tidy -> tidied` → **Caja A**
    - `stop -> stopped` → **Caja B**
  - **Pista:** Remember the rule we practised in class and check the sentence carefully.
  - **Refuerzo positivo:** Well done! That sounds just like natural British English.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-3** | `multiple_choice` | `GET3-BM4-CONNECTORS-HAD-TO` | Estado: `approved`
  - **Enunciado:** First, I tidied my room. Second, I watched TV. Which sentence is right?
  - A) After I tidied my room, I watched TV. **(Correcta)**
  - B) After I tidied my room, I watch TV.
  - C) Before I tidied my room, I watched TV.
  - **Pista:** Check the order of events AND make sure BOTH verbs are in the past!
  - **Refuerzo positivo:** Super effort! Keep going!
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-4** | `short_text_cloze` | `GET3-BM3-ADJ-COMP-CLOZE` | Estado: `approved`
  - **Enunciado:** Read the text about the blue whale and choose the right words.
  - **Texto con huecos:** The blue whale is the [1] animal in the world. It is even bigger [2] the biggest dinosaurs! A blue whale can be thirty metres long, so it is [3] than two buses. Blue whales live in the sea, but they aren't fish. They [4] to swim to the top of the water to breathe. Baby whales drink their mother's milk and they grow very [5].
    - Hueco `[1]` (Opciones: big, bigger, biggest) → **biggest**
    - Hueco `[2]` (Opciones: than, that, then) → **than**
    - Hueco `[3]` (Opciones: long, longer, longest) → **longer**
    - Hueco `[4]` (Opciones: has, have, having) → **have**
    - Hueco `[5]` (Opciones: quick, quicker, quickly) → **quickly**
  - **Pista:** Remember the rule we practised in class and check the sentence carefully.
  - **Refuerzo positivo:** Lovely job! You remembered what we practised in class.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-5** | `multiple_choice` | `GET3-BM4-IRREGULAR-HEROES` | Estado: `approved`
  - **Enunciado:** Sam ran after Spot, but he ___ and hurt his knee.
  - A) fell **(Correcta)**
  - B) falled
  - C) fall
  - **Pista:** 'Fall' is an irregular verb!
  - **Refuerzo positivo:** Fantastic! You nailed that challenge.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-6** | `short_text_cloze` | `GET3-BM4-MOVERS-PART5-STORY` | Estado: `approved`
  - **Enunciado:** Read 'The Roman coin' and complete each gap with 1, 2, or 3 words ONLY. Story: Marcus lived in a Roman town near a big river. One morning, before breakfast, he walked to the river with his dog, Rufus. Rufus started to dig next to an old stone wall. Marcus looked in the hole and saw a gold coin! He picked it up and carried it home. 'You have to show it to the teacher,' his father said. After lunch, Marcus visited his teacher.
  - **Texto con huecos:** 1. Marcus walked to the river [1] breakfast. 2. The dog started to dig next to [2]. 3. Marcus had to show the coin to [3]. 4. Marcus visited his teacher [4].
    - Hueco `[1]` (Abierto (Movers Part 5, máx. 3 palabras)) → **before**
    - Hueco `[2]` (Abierto (Movers Part 5, máx. 3 palabras)) → **an old wall, a stone wall**
    - Hueco `[3]` (Abierto (Movers Part 5, máx. 3 palabras)) → **the teacher, his teacher**
    - Hueco `[4]` (Abierto (Movers Part 5, máx. 3 palabras)) → **after lunch**
  - **Pista:** Remember the rule we practised in class and check the sentence carefully.
  - **Refuerzo positivo:** Great thinking! You are getting stronger every day.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-7** | `fill_blank_bank` | `GET3-BM4-REGULAR-SPELLING` | Estado: `approved`
  - **Enunciado:** Write the Past Simple of CARRY.
  - **Frase:** `A Roman boy ___ water from the river.`
  - **Banco de palabras:** carried, carryed, caried | `allow_free_typing=False`
  - **Respuestas aceptadas:** carried
  - **Pista:** Remember the rule we practised in class and check the sentence carefully.
  - **Refuerzo positivo:** Spot on! Wonderful accuracy.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`

#### Banda `PLUS` — `GET 3 — Daily Practice` (7 ejercicios · ~8 min · Aprobación: 100.0%)

- **ex-1** | `multiple_choice` | `GET3-U7-GRAM-PAST-REGULAR` | Estado: `approved`
  - **Enunciado:** Choose the correct negative sentence in the past.
  - A) She didn't visit the museum yesterday. **(Correcta)**
  - B) She didn't visited the museum yesterday.
  - C) She not visited the museum yesterday.
  - **Pista:** After 'didn't', drop the '-ed'!
  - **Refuerzo positivo:** Brilliant work! You spotted the right English form.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-2** | `fill_blank_bank` | `GET3-BM4-REGULAR-SPELLING` | Estado: `approved`
  - **Enunciado:** Write the Past Simple of CARRY.
  - **Frase:** `A Roman boy ___ water from the river.`
  - **Banco de palabras:** carried, carryed, caried | `allow_free_typing=True`
  - **Respuestas aceptadas:** carried
  - **Pista:** Check both the meaning and the exact grammar pattern before you confirm.
  - **Refuerzo positivo:** Well done! That sounds just like natural British English.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-3** | `multiple_choice` | `GET3-BM4-CONNECTORS-HAD-TO` | Estado: `approved`
  - **Enunciado:** First, I tidied my room. Second, I watched TV. Which sentence is right?
  - A) After I tidied my room, I watched TV. **(Correcta)**
  - B) After I tidied my room, I watch TV.
  - C) Before I tidied my room, I watched TV.
  - **Pista:** Check the order of events AND make sure BOTH verbs are in the past!
  - **Refuerzo positivo:** Super effort! Keep going!
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-4** | `short_text_cloze` | `GET3-BM3-ADJ-COMP-CLOZE` | Estado: `approved`
  - **Enunciado:** Read the text about the blue whale and choose the right words.
  - **Texto con huecos:** The blue whale is the [1] animal in the world. It is even bigger [2] the biggest dinosaurs! A blue whale can be thirty metres long, so it is [3] than two buses. Blue whales live in the sea, but they aren't fish. They [4] to swim to the top of the water to breathe. Baby whales drink their mother's milk and they grow very [5].
    - Hueco `[1]` (Opciones: big, bigger, biggest) → **biggest**
    - Hueco `[2]` (Opciones: than, that, then) → **than**
    - Hueco `[3]` (Opciones: long, longer, longest) → **longer**
    - Hueco `[4]` (Opciones: has, have, having) → **have**
    - Hueco `[5]` (Opciones: quick, quicker, quickly) → **quickly**
  - **Pista:** Check both the meaning and the exact grammar pattern before you confirm.
  - **Refuerzo positivo:** Lovely job! You remembered what we practised in class.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-5** | `dialogue_response` | `GET3-BM4-IRREGULAR-HEROES` | Estado: `approved`
  - **Enunciado:** Read Grandma's answer carefully and pick the right question.
  - **Grandma:** *"Aunt Sue wanted to buy chocolates, but the shop was closed, so she bought flowers!"*
  - A) What did Aunt Sue buy for you? **(Correcta)**
  - B) What did Aunt Sue bought for you?
  - C) Did Aunt Sue buyed chocolates?
  - **Pista:** Remember: 'did' always takes the base verb!
  - **Refuerzo positivo:** Fantastic! You nailed that challenge.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-6** | `short_text_cloze` | `GET3-BM4-MOVERS-PART5-STORY` | Estado: `approved`
  - **Enunciado:** Read 'The Roman coin' and complete each gap with 1, 2, or 3 words ONLY. Story: Marcus lived in a Roman town near a big river. One morning, before breakfast, he walked to the river with his dog, Rufus. Rufus started to dig next to an old stone wall. Marcus looked in the hole and saw a gold coin! He picked it up and carried it home. 'You have to show it to the teacher,' his father said. After lunch, Marcus visited his teacher.
  - **Texto con huecos:** 1. Marcus walked to the river [1] breakfast. 2. The dog started to dig next to [2]. 3. Marcus had to show the coin to [3]. 4. Marcus visited his teacher [4].
    - Hueco `[1]` (Abierto (Movers Part 5, máx. 3 palabras)) → **before**
    - Hueco `[2]` (Abierto (Movers Part 5, máx. 3 palabras)) → **an old wall, a stone wall**
    - Hueco `[3]` (Abierto (Movers Part 5, máx. 3 palabras)) → **the teacher, his teacher**
    - Hueco `[4]` (Abierto (Movers Part 5, máx. 3 palabras)) → **after lunch**
  - **Pista:** Check both the meaning and the exact grammar pattern before you confirm.
  - **Refuerzo positivo:** Great thinking! You are getting stronger every day.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`
- **ex-7** | `bucket_sort` | `GET3-BM4-REGULAR-SPELLING` | Estado: `approved`
  - **Enunciado:** Sort each verb into its Past Simple spelling box!
  - **Caja A:** y -> ied (carried) | **Caja B:** double consonant + ed (stopped)
    - `cry -> cried` → **Caja A**
    - `drop -> dropped` → **Caja B**
    - `tidy -> tidied` → **Caja A**
    - `stop -> stopped` → **Caja B**
  - **Pista:** Check both the meaning and the exact grammar pattern before you confirm.
  - **Refuerzo positivo:** Spot on! Wonderful accuracy.
  - **Revisión docente:** `[ ] Aprobado sin edición`  `[ ] Edición menor`  `[ ] Error pedagógico`

