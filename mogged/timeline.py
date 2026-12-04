"""Master timeline, built from the MEASURED clip lengths in build/clips.json.
Voice placements, SFX hits, music automation, word-level caption timings and lip-sync lookup."""
import json, os, math
ROOT = os.path.dirname(os.path.abspath(__file__))
CLIPS = json.load(open(os.path.join(ROOT, 'build', 'clips.json')))
FPS, DUR = 30, 60.0

# ElevenLabs word timings (seconds in the RAW clip, tags removed) -> remapped by trim + tempo below
WORDS = {
 'milo_vo_01_hook': [('Storytime.', .24, 1.2), ('I', 1.52, 1.6), ('got', 1.68, 1.92), ('MOGGED...', 2.16, 2.96), ('by', 3.33, 3.36), ('MYSELF.', 3.44, 4.56)],
 'milo_vo_02_party': [('Every', .16, .4), ('weekend,', .48, 1.2), ('the', 1.28, 1.44), ('whole', 1.52, 1.76), ('city', 1.92, 2.16), ('goes', 2.24, 2.4), ('out', 2.48, 2.64),
                      ('partying...', 2.76, 3.68), ('except', 3.88, 4.08), ('me.', 4.16, 4.72)],
 'milo_03_huss': [('HUSS!', .16, 1.12)],
 'milo_vo_04_neighbor': [('Then', .16, .32), ('THIS', .4, .56), ('guy', .64, .8), ('moved', .92, 1.04), ('in', 1.12, 1.2), ('next', 1.32, 1.44), ('door.', 1.52, 2.08),
                         ('He', 2.32, 2.48), ('looked', 2.56, 2.68), ('exactly', 2.72, 3.36), ('like', 3.44, 3.68), ('me...', 3.76, 4.2), ('if', 4.48, 4.56), ('I', 4.64, 4.68),
                         ('got', 4.72, 4.8), ('a', 4.88, 5.04), ('software', 5.28, 5.52), ('update.', 5.6, 6.32)],
 'jaz_05_whosthat': [("Who's", .72, 1.12), ('THAT?!', 1.2, 2.08)],
 'milo2_06_sup': [('Sup,', .32, .88), ('bre.', .96, 1.68)],
 'milo_vo_07_montage': [('He', .16, .32), ('mogged', .36, .64), ('me', .72, .8), ('at', .84, .88), ('the', .96, 1.04), ('coffee', 1.2, 1.36), ('shop.', 1.44, 2.04),
                        ('He', 2.32, 2.48), ('mogged', 2.52, 2.72), ('me', 2.8, 2.88), ('at', 2.92, 2.96), ('the', 3.04, 3.12), ('gym.', 3.2, 3.76),
                        ('He', 4.08, 4.24), ('mogged', 4.32, 4.64), ('me...', 4.88, 5.17), ('in', 5.23, 5.28), ('my', 5.4, 5.52), ('OWN', 5.6, 5.84), ('mirror.', 5.92, 6.64)],
 'milo2_08_yougood': [('You', .24, .32), ('good,', .4, .68), ('bre?', .72, 1.28)],
 'milo_vo_09_nonchalant': [('So', .16, .24), ('I', .32, .4), ('did', .48, .64), ('what', .72, .88), ('any', 1.0, 1.12), ('man', 1.2, 1.28), ('would', 1.36, 1.52), ('do.', 1.64, 2.08),
                           ('I', 2.4, 2.56), ('acted...', 2.64, 3.52), ('nonchalant.', 3.64, 4.64)],
 'milo_10_whoareyou': [('WHO', .08, .32), ('ARE', .56, .8), ('YOU?!', .96, 1.52)],
 'milo2_11_imyou': [("I'm", .16, .4), ('you,', .56, .84), ('bre.', .88, 1.6), ('From', 1.92, 2.08), ('next', 2.16, 2.4), ('year.', 2.48, 3.12)],
 'milo2_12_onetime': [('I', .24, .28), ('went', .32, .48), ('out...', .56, 1.68), ('ONE', 1.76, 1.92), ('time.', 2.0, 2.72)],
 'milo2_13_breno': [('Bre...', .24, .56), ('no...', .56, 2.08)],
 'milo_vo_14_stayedin': [('Anyway.', .53, .8), ('I', 1.36, 1.52), ('stayed', 1.6, 1.84), ('in.', 1.96, 2.48)],
 'milo_15_huss_quiet': [('Huss.', .24, .96)],
}

def ptime(clip, traw):
    c = CLIPS[clip]
    return max(0.0, (traw - c['lead_raw']) / c['tempo'])

# montage narration is split into three pieces, one per montage shot
MONT = 'milo_vo_07_montage'
SPLIT_A, SPLIT_B = ptime(MONT, 2.2), ptime(MONT, 3.95)

# (clip, start, speaker, lipsync, clip_in, clip_out)  clip_in/out in processed seconds
V = []
def voice(clip, start, lipsync=False, cin=0.0, cout=None, who=None):
    cout = CLIPS[clip]['dur'] if cout is None else cout
    V.append(dict(clip=clip, start=start, who=who or CLIPS[clip]['speaker'], lip=lipsync, cin=cin, cout=cout))

voice('milo_vo_01_hook', 0.05, True)
voice('milo_vo_02_party', 3.75)
voice('milo_03_huss', 7.85, True)
voice('milo_vo_04_neighbor', 9.55)
voice('jaz_05_whosthat', 14.75, True)
voice('milo2_06_sup', 16.35, True)
voice(MONT, 18.10, cin=0.0, cout=SPLIT_A)
voice('milo2_08_yougood', 19.90, True)
voice(MONT, 21.05, cin=SPLIT_A, cout=SPLIT_B)
voice('milo2_08_yougood', 22.85, True)
voice('milo2_08_yougood', 25.95, True)
voice(MONT, 27.05, cin=SPLIT_B)
voice('milo2_08_yougood', 29.20, True)
voice('milo_vo_09_nonchalant', 30.15)
voice('milo_10_whoareyou', 39.15, True)
voice('milo2_11_imyou', 42.95, True)
voice('milo2_12_onetime', 46.45, True)
voice('milo2_13_breno', 52.10, True)
voice('milo_vo_14_stayedin', 53.55, True)
voice('milo_15_huss_quiet', 55.45, True)

# SFX: (name, time, gain_db)
SFX = [
 ('sfx_mogged_stamp', 1.75, 0), ('sfx_whip_swoosh', 3.42, -4),
 ('sfx_party_wall', 3.55, -9), ('sfx_puzzle_click_confetti', 7.55, 0), ('sfx_whip_swoosh', 9.28, -4),
 ('sfx_slowmo_whoosh_wind', 10.15, -2), ('sfx_sparkle', 11.0, -3), ('sfx_sparkle', 12.1, -9), ('sfx_whip_swoosh', 14.55, -5),
 ('sfx_sparkle', 16.40, -4), ('sfx_sparkle', 17.40, -6), ('sfx_whip_swoosh', 17.88, -4),
 ('sfx_bored_sigh', 18.35, -6), ('sfx_sparkle', 19.55, -4), ('sfx_mogged_stamp', 20.65, 0), ('sfx_whip_swoosh', 20.88, -4),
 ('sfx_gym_clank', 22.30, -1), ('sfx_sparkle', 22.40, -5), ('sfx_mogged_stamp', 23.60, 0), ('sfx_whip_swoosh', 23.88, -4),
 ('sfx_body_thud', 24.50, 0), ('sfx_elevator_ding', 25.25, -2), ('sfx_sparkle', 25.40, -4), ('sfx_mogged_stamp', 26.70, 0),
 ('sfx_whip_swoosh', 26.88, -4), ('sfx_sparkle', 28.15, -4), ('sfx_mogged_stamp', 28.75, 0), ('sfx_whip_swoosh', 29.90, -4),
 ('sfx_sparkle', 31.10, -6), ('sfx_body_thud', 34.05, 0), ('sfx_squeak_whistle', 34.95, -1), ('sfx_coffee_pop_splash', 35.85, 0),
 ('sfx_body_thud', 37.55, -3), ('sfx_whip_swoosh', 38.18, -4),
 ('sfx_door_pound', 38.30, 0), ('sfx_thunder', 38.70, -2), ('sfx_slowmo_whoosh_wind', 40.40, -3), ('sfx_sparkle', 40.60, -4),
 ('sfx_sparkle', 42.90, -3), ('sfx_sparkle', 44.60, -5), ('sfx_record_scratch', 45.50, 0), ('sfx_jaw_drop', 45.80, 0),
 ('sfx_whip_swoosh', 46.80, -4), ('sfx_party_wall', 46.85, -12), ('sfx_sparkle', 47.65, -2), ('sfx_whip_swoosh', 48.33, -4),
 ('sfx_whip_swoosh', 48.85, -6), ('sfx_whip_swoosh', 51.40, -5), ('sfx_body_thud', 51.82, 0), ('sfx_glitch_fade', 52.05, -1),
 ('sfx_knock_knock', 57.00, 0),
]
# music: freeze-frame drop-outs and the silence beat before the knock (start, end, level)
MUSIC_DIPS = [(7.50, 8.60, 0.0), (45.45, 46.45, 0.0), (50.25, 51.30, 0.35), (56.70, 57.85, 0.12)]
PARTY_WALL_LEN = {3.55: 3.95, 46.85: 0.8}


# ---------------------------------------------------------------- lip sync
def talk(who, t):
    best = 0.0
    for v in V:
        if v['who'] != who or not v['lip']: continue
        lt = t - v['start'] + v['cin']
        if v['cin'] <= lt < v['cout']:
            env = CLIPS[v['clip']]['env']
            i = lt * FPS
            i0 = int(i); k = i - i0
            e0 = env[min(i0, len(env) - 1)]; e1 = env[min(i0 + 1, len(env) - 1)]
            e = e0 + (e1 - e0) * k
            best = max(best, min(1.0, max(0.0, (e - 0.1) / 0.55)))
    return best

def speaking(who, t):
    for v in V:
        if v['who'] == who and v['start'] <= t < v['start'] + v['cout'] - v['cin']:
            return True
    return False


# ---------------------------------------------------------------- captions
COLORS = {'milo': '#ffffff', 'milo2': '#ffcf3a', 'jaz': '#fff04a', 'barista': '#5be38a'}
KEY = {'mogged', 'huss', 'bre', 'nonchalant', 'myself', 'that', 'one', 'who', 'are', 'you', 'this', 'own', 'update', 'next'}
SHOUT = {'milo_vo_01_hook': {'MOGGED...', 'MYSELF.'}, 'milo_03_huss': {'HUSS!'}, 'jaz_05_whosthat': {'THAT?!'},
         'milo_10_whoareyou': {'WHO', 'ARE', 'YOU?!'}}

def build_captions():
    words = []
    for v in V:
        clip = v['clip']
        for (w, a, b) in WORDS[clip]:
            pa, pb = ptime(clip, a), ptime(clip, b)
            split = v['cout'] < CLIPS[clip]['dur'] - 1e-3
            if pa < v['cin'] - 1e-3 or (split and pa >= v['cout']): continue
            pa = min(pa, v['cout'] - 0.25); pb = max(pb, pa + 0.2)
            words.append(dict(w=w, t0=v['start'] + pa - v['cin'], t1=v['start'] + min(pb, v['cout']) - v['cin'],
                              who=v['who'], clip=clip, key=w.strip('.,!?\'"').lower().replace("'s", '') in KEY,
                              shout=w in SHOUT.get(clip, ())))
    words.sort(key=lambda d: d['t0'])
    pages, cur = [], []
    for i, w in enumerate(words):
        if cur and (len(cur) >= 3 or w['clip'] != cur[-1]['clip'] or w['t0'] - cur[-1]['t1'] > 0.45
                    or cur[-1]['w'][-1] in '.!?'):
            pages.append(cur); cur = []
        cur.append(w)
    if cur: pages.append(cur)
    out = []
    for i, pg in enumerate(pages):
        a = pg[0]['t0'] - 0.02
        b = pg[-1]['t1'] + 0.3
        if i + 1 < len(pages): b = min(b, pages[i + 1][0]['t0'] - 0.02)
        out.append(dict(t0=a, t1=b, words=pg))
    return out

CAPTIONS = build_captions()

if __name__ == '__main__':
    for v in V:
        print(f"{v['clip']:24s} {v['start']:6.2f} -> {v['start'] + v['cout'] - v['cin']:6.2f}")
    for c in CAPTIONS:
        print(f"{c['t0']:6.2f}-{c['t1']:6.2f}  " + ' '.join(w['w'] for w in c['words']))
