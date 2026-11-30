// Timeline: the single source of truth for picture, subtitles and mix
export const DUR = 61.0;

// narration: [id, start, displayed text]
export const VO = [
  ['v1', 1.0, '2011. A game jam at Epic Games. One idea: build a fort, then hold it.'],
  ['v2', 8.6, 'That December, it was revealed on stage: a game about building and surviving.'],
  ['v3', 15.9, 'Then came years of rebuilding: a new engine, new art, and a new plan.'],
  ['v4', 23.0, 'In July 2017, Save the World arrived: friends building forts against a deadly storm.'],
  ['v5', 31.0, 'That summer, battle royale games were taking off.'],
  ['v6', 34.6, 'So a small team took the map, the building and the storm, and made a free mode in about two months.'],
  ['v7', 43.4, 'September 26, 2017. One hundred players. One bus. One island.'],
  ['v8', 49.9, 'Within a year, it was one of the biggest games in the world.'],
  ['v9', 56.3, 'And it all started with a wall.'],
];
// long lines shown in two parts, cut in a pause (seconds into the line, from words.json)
export const VO_SPLIT = {
  v1: [[2.9, '2011. A game jam at Epic Games.', 'One idea: build a fort, then hold it.']],
  v2: [[2.1, 'That December, it was revealed on stage:', 'a game about building and surviving.']],
  v4: [[3.3, 'In July 2017, Save the World arrived:', 'friends building forts against a deadly storm.']],
  v6: [[3.5, 'So a small team took the map, the building and the storm,', 'and made a free mode in about two months.']],
  v7: [[2.4, 'September 26, 2017.', 'One hundred players. One bus. One island.']],
};

// page turns [start, end]: old pieces fold at start, leaf curls between, new pieces rise near the end
export const TURNS = [[6.7, 8.3], [14.2, 15.8], [21.7, 23.0], [32.5, 34.1], [42.0, 43.4]];
// spreads: 0 workshop, 1 stage, 2 blueprint, 3 storm, 4 calendar, 5 island
export const NSPREAD = 6;

// key moments (seconds)
export const T = {
  wallUp: 0.35,
  title: [2.4, 6.5],
  engine: 18.0, art: 18.9, plan: 19.9,
  silence: [30.0, 31.0],
  flips: [35.0, 36.1, 37.0, 37.8, 38.5, 39.1, 39.6, 40.0],
  months: 40.2,
  bus: 44.0, players: 46.0, bigCrane: 49.6,
  ending: 53.6, silence2: [55.4, 56.3],
};
