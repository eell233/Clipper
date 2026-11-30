// Schematic of Tokyo's subway network inside and around the JR Yamanote loop, drawn on an octilinear grid.
// Unofficial: the geometry is our own drawing, not an operator's map. Units: G = 1 grid step = 100 world units.
// x grows east, y grows south. Selected stations only. Names: Japanese (native line) above English.
// Lines: {id, color, route, mode?, bullet?, ink?, loop?}. Route items: 'ID' | ['ID', dx, dy] (offset) | [x, y] (bend) | '/'.
(function () {
const G = 100;
const ST = {
  // ---- Yamanote loop (JR East)
  IKB: [11, 9, '池袋', 'Ikebukuro', 1],
  SGM: [14, 9, '巣鴨', 'Sugamo', 2],
  KMG: [16, 9, '駒込', 'Komagome', 2],
  NNP: [19, 9, '西日暮里', 'Nishi-Nippori', 2],
  UEN: [21, 11, '上野', 'Ueno', 1],
  AKB: [21, 13.5, '秋葉原', 'Akihabara', 2],
  TKY: [21, 17, '東京', 'Tokyo', 1],
  YRK: [21, 19, '有楽町', 'Yūrakuchō', 2],
  SMB: [21, 20.5, '新橋', 'Shimbashi', 2],
  HMM: [21, 22, '浜松町・大門', 'Hamamatsuchō · Daimon', 2],
  TMC: [19.5, 23.5, '田町・三田', 'Tamachi · Mita', 2],
  SNG: [18, 25, '品川', 'Shinagawa', 1],
  GTD: [16, 25, '五反田', 'Gotanda', 2],
  MGR: [14, 25, '目黒', 'Meguro', 2],
  EBS: [12.8, 23.8, '恵比寿', 'Ebisu', 2],
  SBY: [11, 22, '渋谷', 'Shibuya', 1],
  HRJ: [11, 20, '原宿・明治神宮前', 'Harajuku · Meiji-jingūmae', 2],
  SJK: [11, 16, '新宿', 'Shinjuku', 1],
  TDB: [11, 13, '高田馬場', 'Takadanobaba', 2],
  // ---- north-east and the Sumida
  KSJ: [24.6, 5, '北千住', 'Kita-Senju', 2],
  MSJ: [23, 6.6, '南千住', 'Minami-Senju', 3],
  AKS: [24.2, 11, '浅草', 'Asakusa', 2],
  OSG: [27.2, 11, '押上', 'Oshiage', 2],
  KRM: [24.2, 13, '蔵前', 'Kuramae', 2],
  RYG: [25.6, 14.4, '両国', 'Ryōgoku', 3],
  KNS: [27.2, 14, '錦糸町', 'Kinshichō', 3],
  MRS: [26, 16.6, '森下', 'Morishita', 2],
  SMY: [27.2, 16.6, '住吉', 'Sumiyoshi', 2],
  KSS: [26.4, 17.8, '清澄白河', 'Kiyosumi-Shirakawa', 2],
  HOJ: [29.6, 16.6, '東大島', 'Higashi-Ōjima', 3],
  MYW: [33.4, 16.6, '本八幡', 'Motoyawata', 3],
  MNC: [25.9, 19, '門前仲町', 'Monzen-Nakachō', 2],
  TYC: [28.2, 19, '東陽町', 'Tōyōchō', 3],
  NSK: [30.8, 19, '西葛西', 'Nishi-Kasai', 3],
  NFB: [33.6, 19, '西船橋', 'Nishi-Funabashi', 3],
  TSM: [24.2, 20.7, '月島', 'Tsukishima', 2],
  TYS: [25.6, 22.1, '豊洲', 'Toyosu', 3],
  SKB: [28.6, 22.1, '新木場', 'Shin-Kiba', 3],
  // ---- the core east of the palace
  UOK: [20.2, 11.8, '上野御徒町', 'Ueno-Okachimachi', 3],
  KND: [22.3, 14.2, '神田', 'Kanda', 3],
  MKM: [22.3, 15.9, '三越前', 'Mitsukoshimae', 2],
  NHB: [22.3, 16.7, '日本橋', 'Nihombashi', 2],
  KYB: [23.6, 16.7, '茅場町', 'Kayabachō', 2],
  SIG: [24.2, 17.8, '水天宮前', 'Suitengūmae', 3],
  GNZ: [22.3, 18.3, '銀座', 'Ginza', 1],
  OTM: [20, 16, '大手町', 'Ōtemachi', 1],
  OCN: [19.2, 13.6, '御茶ノ水', 'Ochanomizu', 2],
  KRK: [17, 12.6, '後楽園・春日', 'Kōrakuen · Kasuga', 2],
  JMB: [18.6, 16, '神保町', 'Jimbōchō', 2],
  KDS: [17.4, 16, '九段下', 'Kudanshita', 2],
  IDB: [16, 14.5, '飯田橋', 'Iidabashi', 2],
  ICG: [15.2, 16.2, '市ケ谷', 'Ichigaya', 2],
  YTY: [15.1, 17.2, '四ツ谷', 'Yotsuya', 2],
  NGT: [15.2, 19.6, '永田町', 'Nagatachō', 2],
  KSM: [18.8, 18.3, '霞ケ関', 'Kasumigaseki', 2],
  TRN: [19.2, 20.5, '虎ノ門', 'Toranomon', 3],
  TMS: [17.6, 20.5, '溜池山王', 'Tameike-Sannō', 2],
  AKM: [15.7, 20.5, '赤坂見附', 'Akasaka-Mitsuke', 2],
  AOY: [14.2, 22, '青山一丁目', 'Aoyama-Itchōme', 2],
  OMS: [12.6, 22, '表参道', 'Omotesandō', 2],
  NGZ: [14.5, 19.6, '乃木坂', 'Nogizaka', 3],
  RPG: [15.9, 22.8, '六本木', 'Roppongi', 2],
  AZJ: [17, 22, '麻布十番', 'Azabu-Jūban', 2],
  SKT: [17, 23.5, '白金高輪', 'Shirokane-Takanawa', 2],
  NMG: [12, 24.6, '中目黒', 'Naka-Meguro', 3],
  // ---- west and north
  YUH: [8.6, 20, '代々木上原', 'Yoyogi-Uehara', 3],
  SJS: [12.6, 16, '新宿三丁目', 'Shinjuku-Sanchōme', 2],
  HSJ: [12.6, 14, '東新宿', 'Higashi-Shinjuku', 2],
  TCM: [9.6, 16.8, '都庁前', 'Tochōmae', 2],
  NKS: [7.8, 15.4, '中野坂上', 'Nakano-Sakaue', 2],
  OGK: [4.2, 15.4, '荻窪', 'Ogikubo', 3],
  NKN: [6, 13, '中野', 'Nakano', 3],
  NRM: [5, 10, '練馬', 'Nerima', 3],
  HKG: [2.4, 7.4, '光が丘', 'Hikarigaoka', 3],
  WKS: [3.6, 4.4, '和光市', 'Wakōshi', 3],
  KTM: [6.6, 7.4, '小竹向原', 'Kotake-Mukaihara', 2],
  AIW: [14, 3, '赤羽岩淵', 'Akabane-Iwabuchi', 3],
  OJI: [14, 5.4, '王子', 'Ōji', 3],
  NTK: [8, 3, '西高島平', 'Nishi-Takashimadaira', 3],
  NMK: [13, 28, '西馬込', 'Nishi-Magome', 3],
};

const LINES = [
  { id: 'JY', color: '#9ACD32', bullet: 'JY', loop: true, route: ['IKB', 'SGM', 'KMG', 'NNP', 'UEN', 'AKB', 'TKY', 'YRK', 'SMB', 'HMM', 'TMC', 'SNG', 'GTD', 'MGR', 'EBS', 'SBY', 'HRJ', 'SJK', 'TDB', 'IKB'] },
  { id: 'G', color: '#FF9500', route: ['AKS', 'UEN', 'KND', 'MKM', 'NHB', 'GNZ', '/', 'SMB', 'TRN', 'TMS', 'AKM', ['AOY', 0, -.1], ['OMS', 0, -.1], ['SBY', 0, -.1]] },
  { id: 'M', color: '#F62E36', route: ['OGK', 'NKS', ['SJK', 0, -.1], ['SJS', 0, -.1], 'YTY', '/', [15.7, 17.8], 'AKM', '/', ['KSM', 0, -.1], ['GNZ', 0, -.1], 'TKY', 'OTM', ['OCN', -.1, 0], 'KRK', '/', ['IKB', .07, -.07]] },
  { id: 'H', color: '#B5B5AC', ink: true, route: ['KSJ', 'MSJ', ['UEN', .2, 0], ['AKB', .2, 0], 'KYB', ['GNZ', 0, .1], ['KSM', 0, .1], 'RPG', 'EBS', 'NMG'] },
  { id: 'T', color: '#009BBF', route: ['NKN', 'TDB', 'IDB', ['KDS', 0, -.2], ['OTM', 0, -.2], 'NHB', 'KYB', 'MNC', 'TYC', 'NSK', 'NFB'] },
  { id: 'C', color: '#00BB85', route: ['KSJ', [23, 5], 'NNP', ['OCN', .1, 0], ['OTM', .2, 0], 'KSM', [17.7, 19.4], 'NGZ', 'OMS', ['HRJ', 0, 0], 'YUH'] },
  { id: 'Y', color: '#C1A470', ink: true, route: [['WKS', 0, -.1], ['KTM', 0, -.1], ['IKB', -.07, .07], '/', ['IDB', .1, 0], ['ICG', .1, 0], ['NGT', .1, -.05], 'YRK', 'TSM', 'TYS', 'SKB'] },
  { id: 'Z', color: '#8F76D6', route: [['SBY', 0, .1], ['OMS', 0, .1], ['AOY', 0, .1], [14.2, 21], 'NGT', '/', 'KDS', 'JMB', 'OTM', 'MKM', 'SIG', 'KSS', 'SMY', 'KNS', 'OSG'] },
  { id: 'N', color: '#00AC9B', route: ['AIW', 'OJI', 'KMG', ['KRK', -.1, 0], ['IDB', -.1, 0], ['ICG', -.1, 0], 'YTY', ['NGT', -.1, .15], ['TMS', 0, .2], 'AZJ', 'SKT', ['MGR', 0, -.1]] },
  { id: 'F', color: '#9C5E31', route: [['WKS', 0, .1], ['KTM', 0, .1], ['IKB', .2, .1], 'HSJ', 'SJS', ['HRJ', .2, 0], ['SBY', .2, .1]] },
  { id: 'A', color: '#E85298', route: ['OSG', 'AKS', 'KRM', ['NHB', .25, 0], '/', [22.9, 17.05], [22.9, 20.5], 'SMB', ['HMM', -.15, 0], ['TMC', -.1, -.1], ['GTD', 0, -.2], 'NMK'] },
  { id: 'I', color: '#0079C2', route: ['NTK', 'SGM', ['KRK', .1, 0], ['JMB', 0, .2], ['OTM', 0, .2], [20, 23], ['TMC', 0, .05], ['SKT', 0, .1], ['MGR', 0, .1]] },
  { id: 'S', color: '#6CBB5A', route: [['SJK', 0, .2], ['SJS', 0, .2], 'ICG', ['KDS', 0, .2], ['JMB', 0, .2], '/', [19.8, 15], [24.4, 15], 'MRS', 'SMY', 'HOJ', 'MYW'] },
  { id: 'E', color: '#B6007A', loop: true, route: ['TCM', 'HSJ', '/', [13.1, 14.5], ['IDB', .1, 0], ['KRK', .1, 0], '/', [17.8, 11.8], 'UOK', 'KRM', 'RYG', '/', [26, 14.8], 'MRS', 'KSS', 'MNC', 'TSM', '/', [22.9, 22], 'HMM', 'AZJ', 'RPG', '/', [15.1, 22], 'AOY', '/', ['SJK', .2, 0], 'TCM'] },
  { id: 'E2', color: '#B6007A', bullet: 'E', route: ['HKG', 'NRM', 'NKS', '/', 'TCM'] },
];

// the Sumida: from the north-west, past Senju, south past Asakusa, into the bay at Tsukishima
const RIVER = [[19, 2], [24.9, 7.9], [24.9, 18], [23.5, 19.4], [23.5, 23.6]];
const BAY = [[18.6, 28], [23, 23.6], [36, 23.6], [36, 31], [18.6, 31]];

function pt(it) {
  if (typeof it === 'string') { const s = ST[it]; if (!s) throw new Error('no station ' + it); return [s[0], s[1]]; }
  if (typeof it[0] === 'string') { const s = ST[it[0]]; if (!s) throw new Error('no station ' + it[0]); return [s[0] + it[1], s[1] + it[2]]; }
  return [it[0], it[1]];
}
const sid = it => typeof it === 'string' ? it : (typeof it[0] === 'string' ? it[0] : null);
function expand(route) {
  const out = [], ids = []; let diagFirst = false;
  for (const it of route) {
    if (it === '/') { diagFirst = true; continue; }
    const p = pt(it);
    if (out.length) {
      const a = out[out.length - 1], dx = p[0] - a[0], dy = p[1] - a[1], ax = Math.abs(dx), ay = Math.abs(dy);
      if (ax > 1e-6 && ay > 1e-6 && Math.abs(ax - ay) > 1e-6) {
        const d = Math.min(ax, ay), sx = Math.sign(dx), sy = Math.sign(dy);
        const bend = diagFirst ? [a[0] + sx * d, a[1] + sy * d] : [p[0] - sx * d, p[1] - sy * d];
        out.push(bend); ids.push(null);
      }
    }
    out.push(p); ids.push(sid(it)); diagFirst = false;
  }
  return { pts: out, ids };
}
const WATER = [
  { id: 'sumida-n', line: RIVER.slice(0, 2), outer: 0.78, inner: 0.72 },          // Senju: the lines cross on bridges
  { id: 'sumida', line: RIVER.slice(1), outer: 0.78, inner: 0.72, tunnel: true },
  { id: 'bay', area: BAY, tunnel: true },
];
const LINKS = [];
window.NET = { G, ST, LINES, WATER, LINKS, pt, sid, expand };
})();
