// Answers as Claude writes them to the owner in this project (invented here, not copied from any
// session): Ukrainian in the plain-words style, a few in English. Each names the labels the card
// must show, or null where the answer must get no card: lists that report, explain, instruct or
// ask, and lists that are not where the answer ends.

export type AnswerFixture = {
  /** What the case is about, in the test titles. */
  name: string
  text: string
  /** The card's labels in order, or null for no card. */
  items: string[] | null
}

const lines = (...rows: string[]): string => rows.join('\n')

const LONG_REASON =
  'Чому саме так: смуга над полем вводу малюється заново після кожного ходу, тож якщо картку ' +
  'показувати раніше, вона блимає й зникає, а натискання може потрапити не туди. Крім того, ' +
  'відповідь іноді приходить частинами, і список у кінці з’являється лише в останній частині. ' +
  'Тому розумніше чекати кінця ходу, а вже тоді шукати пропозиції й малювати кнопки, щоб нічого ' +
  'не стрибало під пальцем і щоб відповідь завжди стосувалась саме того списку, який видно.'

/** Answers that end with numbered proposals: each gets a card. */
export const PROPOSALS: AnswerFixture[] = [
  {
    name: 'Ukrainian next steps with bold titles and a closing question',
    text: lines(
      'Готово: тест на порожній список проходить, `claude plugin test` — 12 з 12.',
      '',
      'Що можна зробити далі:',
      '',
      '1. **Додати тест** на дуже довгу відповідь — хвилин 10.',
      '2. **Прибрати старий скрипт** `Scripts/old_sync.py`: його ніхто не викликає.',
      '3. **Переписати README** простішими словами.',
      '',
      'Які пункти робимо?',
    ),
    items: [
      'Додати тест на дуже довгу відповідь — хвилин 10.',
      'Прибрати старий скрипт Scripts/old_sync.py: його ніхто не викликає.',
      'Переписати README простішими словами.',
    ],
  },
  {
    name: 'a proposal after a diagnosis, with no closing line',
    text: lines(
      'Причина в тому, що смуга малюється раніше, ніж приходить відповідь.',
      '',
      'Пропоную так:',
      '1. Малювати смугу лише після кінця ходу.',
      '2. Ховати її, поки Claude працює.',
    ),
    items: ['Малювати смугу лише після кінця ходу.', 'Ховати її, поки Claude працює.'],
  },
  {
    name: 'English next steps with a closing question',
    text: lines(
      'The band now waits for the turn to end.',
      '',
      'Next steps I can take:',
      '1. Wire the card into the pane as well.',
      '2. Add a test for a ten-item list.',
      '',
      'Want me to go ahead with both?',
    ),
    items: ['Wire the card into the pane as well.', 'Add a test for a ten-item list.'],
  },
  {
    name: 'two options and a question which one',
    text: lines(
      'Є два шляхи:',
      '',
      '1. Швидкий: лишити як є і дописати тест.',
      '2. Надійний: переписати розбір списку з нуля.',
      '',
      'Який обираєш?',
    ),
    items: ['Швидкий: лишити як є і дописати тест.', 'Надійний: переписати розбір списку з нуля.'],
  },
  {
    name: 'items numbered 1), with sub-bullets and an indented paragraph',
    text: lines(
      'Далі я б зробив так:',
      '',
      '1) Додати поле `sent` у стан мода.',
      '   - кнопки ховаються одразу після натискання;',
      '   - друге натискання нічого не шле.',
      '2) Показувати «Надіслано» замість кнопок.',
      '',
      '   Це ще один рядок пояснення до другого пункту.',
      '3) Оновити README.',
    ),
    items: ['Додати поле sent у стан мода.', 'Показувати «Надіслано» замість кнопок.', 'Оновити README.'],
  },
  {
    name: 'findings followed by a question whether to fix them',
    text: lines(
      'Знайшов три причини, чому картка не з’являлась:',
      '',
      '1. Відповідь закінчувалась порожнім рядком.',
      '2. Нумерація починалась з нуля.',
      '3. Список стояв усередині блоку коду.',
      '',
      'Виправити всі три?',
    ),
    items: [
      'Відповідь закінчувалась порожнім рядком.',
      'Нумерація починалась з нуля.',
      'Список стояв усередині блоку коду.',
    ],
  },
  {
    name: 'a heading "Наступні кроки" after a report section',
    text: lines(
      '## Що зроблено',
      '',
      'Смуга з’являється після відповіді й ховається, поки Claude працює.',
      '',
      '## Наступні кроки',
      '',
      '1. Перевірити смугу в застосунку.',
      '2. Записати короткий звіт.',
    ),
    items: ['Перевірити смугу в застосунку.', 'Записати короткий звіт.'],
  },
  {
    name: 'the README trial: three next steps and "which ones"',
    text: lines(
      'Ось три наступні кроки для цієї задачі:',
      '',
      '1. **Тест** — додати перевірку на список з десяти пунктів.',
      '2. **Документація** — дописати в README, як вимкнути мод.',
      '3. **Перевірка в застосунку** — пройти кроки «Спробувати» на десктопі.',
      '',
      'Які з них робити?',
    ),
    items: [
      'Тест — додати перевірку на список з десяти пунктів.',
      'Документація — дописати в README, як вимкнути мод.',
      'Перевірка в застосунку — пройти кроки «Спробувати» на десктопі.',
    ],
  },
  {
    name: 'what is left, with no closing question',
    text: lines('Майже все готово, усі тести проходять.', '', 'Лишилось:', '1. Перевірити смугу на десктопі.', '2. Записати звіт.'),
    items: ['Перевірити смугу на десктопі.', 'Записати звіт.'],
  },
  {
    name: 'English "I could also" with a CRLF ending',
    text: lines(
      'All 12 tests pass.',
      '',
      'I could also:',
      '1. Cap the card at nine items.',
      '2. Hide the band while a subagent transcript is open.',
    ).replace(/\n/g, '\r\n'),
    items: ['Cap the card at nine items.', 'Hide the band while a subagent transcript is open.'],
  },
]

/** Answers whose numbered list is no set of proposals, or not where the answer ends: no card. */
export const NOT_PROPOSALS: AnswerFixture[] = [
  {
    name: 'a report of what was done, in the past tense',
    text: lines(
      'Готово. Що зроблено:',
      '',
      '1. Додав тест на порожній список.',
      '2. Виправив шлях до фікстур.',
      '3. Оновив README.',
      '',
      'Усі перевірки проходять.',
    ),
    items: null,
  },
  {
    name: 'an explanation of how something works',
    text: lines(
      'Як це працює:',
      '',
      '1. Мод бере останню відповідь Claude.',
      '2. Шукає в кінці нумерований список.',
      '3. Малює під ним картку з кнопками.',
    ),
    items: null,
  },
  {
    name: 'steps for the owner to try it',
    text: lines(
      'Щоб спробувати:',
      '',
      '1. Відкрий нову сесію.',
      '2. Попроси Claude запропонувати три кроки.',
      '3. Натисни «Так» біля першого й «Надіслати».',
    ),
    items: null,
  },
  {
    name: 'proposals followed by a long paragraph: the answer does not end with them',
    text: lines('Пропоную:', '1. Додати тест.', '2. Оновити README.', '', LONG_REASON),
    items: null,
  },
  {
    name: 'a numbered list inside a code block, then a question',
    text: lines('Ось що виведе скрипт:', '', '```text', '1. Перший рядок', '2. Другий рядок', '```', '', 'Запускаємо?'),
    items: null,
  },
  {
    name: 'numbering that does not start at 1',
    text: lines('Далі пропоную:', '', '3. Додати тест.', '4. Оновити README.'),
    items: null,
  },
  {
    name: 'a single item',
    text: lines('Пропоную одне:', '', '1. Перезапустити сесію.'),
    items: null,
  },
  {
    name: 'open questions to the owner',
    text: lines(
      'Перш ніж почати, мені треба знати:',
      '',
      '1. Який колір має бути в кнопки «Так»?',
      '2. Скільки пунктів показувати максимум?',
    ),
    items: null,
  },
  {
    name: 'proposals followed by a table',
    text: lines('Пропоную:', '1. Додати тест.', '2. Оновити README.', '', '| Пункт | Час |', '|---|---|', '| 1 | 10 хв |'),
    items: null,
  },
  {
    name: 'a gap in the numbering',
    text: lines('Пропоную:', '1. Додати тест.', '2. Оновити README.', '4. Прибрати скрипт.'),
    items: null,
  },
  {
    name: 'an English list of changes',
    text: lines(
      "Here's what I changed:",
      '',
      '1. Added the `sent` field to the state.',
      '2. Fixed the narrow layout.',
      '3. Updated the README.',
    ),
    items: null,
  },
  {
    name: 'a list with no word of proposing or asking around it',
    text: lines('Кнопки смуги:', '', '1. «Простіше» — просить переказати відповідь.', '2. «Надіслати» — шле вибрані відповіді.'),
    items: null,
  },
  {
    name: 'ten proposals: more than the card holds',
    text: lines(
      'Пропоную:',
      ...Array.from({ length: 10 }, (_, i) => `${i + 1}. Крок номер ${i + 1}.`),
    ),
    items: null,
  },
  {
    name: 'check results',
    text: lines(
      'Перевірки:',
      '',
      '1. `claude plugin validate --strict` — без зауважень.',
      '2. `claude plugin test` — 35 з 35.',
    ),
    items: null,
  },
  {
    name: 'done work and one question about all of it',
    text: lines('Done:', '', '1. Added the guard.', '2. Fixed the toast text.', '', 'Shall I commit?'),
    items: null,
  },
]
