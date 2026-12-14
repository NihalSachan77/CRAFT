#!/usr/bin/env python3
"""
Simplified IND region account generator for web integration.
Only generates Free Fire guest accounts for IND region.
"""
import os, sys, json, time, random, string, hashlib, hmac, uuid, re
import threading, queue
from datetime import datetime, timezone
import requests, urllib3
from requests.adapters import HTTPAdapter
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
try:
    import blackboxprotobuf
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "blackboxprotobuf", "-q"])
    import blackboxprotobuf

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# Stubs for removed features
PRINT_LOCK = threading.Lock()
def get_random_color(): return ""
def _trigger_expiry(): pass
def _remaining_seconds(): return 999999

class Style:
    RESET_ALL = ""
    BRIGHT = ""
    DIM = ""
class Fore:
    LIGHTGREEN_EX = ""
    RESET = ""
    WHITE = ""
    LIGHTMAGENTA_EX = ""
    LIGHTCYAN_EX = ""
    YELLOW = ""
    RED = ""
    LIGHTYELLOW_EX = ""

# ═══════════════════════════════════════════════════════════
#  ENDPOINTS & CRYPTO CONSTANTS
# ═══════════════════════════════════════════════════════════
URL_GUEST_REGISTER = "https://ffmconnect.live.gop.garenanow.com/api/v2/oauth/guest:register"
URL_TOKEN_GRANT    = "https://ffmconnect.live.gop.garenanow.com/api/v2/oauth/guest/token:grant"

MAIN_KEY = bytes.fromhex(
    '326565343438313965396234353938383435313431303637'
    '6232383136323138373464306435643761663964386637653030'
    '6331653534373135623764316533'
)
AES_KEY = bytes([89,103,38,116,99,37,68,69,117,104,54,37,90,99,94,56])
AES_IV  = bytes([54,111,121,90,68,114,50,50,69,51,121,99,104,106,77,37])
CLIENT_SECRET = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
APP_ID        = 100067
RELEASE_VER   = "OB55"

GAME_VERSION      = "1.132.4"
APP_VERSION_CODE  = "2019121229"
CLIENT_PKG        = "com.dts.freefireth"

BRAND_NAME = "NARUTO CODEX"


# ═══════════════════════════════════════════════════════════
#  REGION SUPPORT
# ═══════════════════════════════════════════════════════════
REGION_LANG = {
    "ME": "ar", "IND": "hi", "ID": "id", "VN": "vi", "TH": "th",
    "BD": "bn", "PK": "ur", "TW": "zh", "CIS": "ru", "SAC": "es", "BR": "pt",
}
SUPPORTED_REGIONS = ["IND", "ID", "VN", "BD", "PK", "TW", "ME", "TH", "CIS", "SAC"]

REGION_CITY = {
    "IND": (b"New Delhi", b"DL"),
    "ID":  (b"Jakarta",   b"JK"),
    "VN":  (b"Hanoi",     b"HN"),
    "BD":  (b"Dhaka",     b"DHA"),
    "PK":  (b"Karachi",   b"SD"),
    "TW":  (b"Taipei",    b"TPE"),
    "ME":  (b"Riyadh",    b"01"),
    "TH":  (b"Bangkok",   b"BKK"),
    "CIS": (b"Moscow",    b"MOW"),
    "SAC": (b"Bogota",    b"DC"),
    "BR":  (b"Sao Paulo", b"SP"),
}

INDIAN_IPS = [
    "49.36.180.10", "49.36.180.22", "49.36.181.15", "49.36.182.45",
    "103.87.24.10", "103.87.24.25", "103.87.25.14", "103.87.25.30",
    "115.99.10.20", "115.99.10.35", "115.99.11.40", "115.99.11.55",
    "49.36.83.10", "49.36.83.22", "49.36.84.15", "49.36.84.30",
    "103.25.12.10", "103.25.12.25", "103.25.13.14", "103.25.13.30",
    "115.99.20.10", "115.99.20.22", "115.99.21.15", "115.99.21.30",
]
BD_IPS = [
    "103.109.214.50", "103.109.214.51", "103.109.214.52",
    "103.109.214.53", "103.109.214.54", "103.109.214.55",
]


def get_major_base(region, is_ghost=False):
    region_upper = (region or "IND").upper()
    if region_upper in ["ME", "TH"]:
        return "loginbp.common.ggbluefox.com"
    return "loginbp.ppmainecoonghj.com"


# ═══════════════════════════════════════════════════════════
#  TUNING
# ═══════════════════════════════════════════════════════════
HTTP_TIMEOUT  = (5, 10)
FAIL_WAIT     = 0.3
MAX_RETRIES   = 3
POOL_CONN     = 500
POOL_MAX      = 1000
PROXY_COOLDOWN_429 = 20
PROXY_COOLDOWN_503 = 45


# ═══════════════════════════════════════════════════════════
#  CONFIG
# ═══════════════════════════════════════════════════════════
CONFIG = {
    "target":        100,
    "threads":       25,
    "output_file":   "accounts.json",
    "nick_prefix":   "NARUTO",
    "nick_max_len":  12,
    "use_proxy":     False,
    "region":        "BD",
    "is_ghost":      False,
    "rarity_threshold": 4,
}


# ═══════════════════════════════════════════════════════════
#  FOLDER SETUP
# ═══════════════════════════════════════════════════════════
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_FOLDER = os.path.join(CURRENT_DIR, "NARUTO_GEN")
TOKENS_FOLDER           = os.path.join(BASE_FOLDER, "TOKENS-JWT")
ACCOUNTS_FOLDER         = os.path.join(BASE_FOLDER, "ACCOUNTS")
RARE_ACCOUNTS_FOLDER    = os.path.join(BASE_FOLDER, "RARE ACCOUNTS")
COUPLES_ACCOUNTS_FOLDER = os.path.join(BASE_FOLDER, "COUPLES ACCOUNTS")
GHOST_FOLDER            = os.path.join(BASE_FOLDER, "GHOST")
GHOST_ACCOUNTS_FOLDER   = os.path.join(GHOST_FOLDER, "ACCOUNTS")
GHOST_RARE_FOLDER       = os.path.join(GHOST_FOLDER, "RAREACCOUNT")
GHOST_COUPLES_FOLDER    = os.path.join(GHOST_FOLDER, "COUPLESACCOUNT")
GHOST_TOKENS_FOLDER     = os.path.join(GHOST_FOLDER, "TOKENS")

for folder in [BASE_FOLDER, TOKENS_FOLDER, ACCOUNTS_FOLDER, RARE_ACCOUNTS_FOLDER,
               COUPLES_ACCOUNTS_FOLDER, GHOST_FOLDER, GHOST_ACCOUNTS_FOLDER,
               GHOST_RARE_FOLDER, GHOST_COUPLES_FOLDER, GHOST_TOKENS_FOLDER]:
    os.makedirs(folder, exist_ok=True)


# ═══════════════════════════════════════════════════════════
#  GLOBALS
# ═══════════════════════════════════════════════════════════
ALL_ACCOUNTS = []
FILE_LOCK    = threading.Lock()
COUNTER_LOCK = threading.Lock()
PRINT_LOCK   = threading.Lock()
PROXY_LOCK   = threading.Lock()
LOCK         = threading.Lock()

TOTAL = 0
SUCCESS_COUNTER = 0
RARE_COUNTER = 0
COUPLES_COUNTER = 0
EXIT_FLAG = False
START_TIME = time.time()

PROXIES = [None]
PROXY_COOLDOWN = {}
CURRENT_PROXY = None


# ═══════════════════════════════════════════════════════════
#  ASYNC SINGLE-THREADED FILE SAVER
# ═══════════════════════════════════════════════════════════
SAVE_QUEUE = queue.Queue()
CACHE_LOCK = threading.Lock()
FILE_DATA_CACHE  = {}
FILE_INDEX_CACHE = {}


def get_cached_file_data(filename):
    with CACHE_LOCK:
        if filename not in FILE_DATA_CACHE:
            data = []
            if os.path.exists(filename):
                try:
                    with open(filename, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        if not isinstance(data, list):
                            data = []
                except Exception:
                    data = []
            FILE_DATA_CACHE[filename] = data
            if "couples" in filename:
                FILE_INDEX_CACHE[filename] = {x.get('couple_id') for x in data if x.get('couple_id')}
            else:
                FILE_INDEX_CACHE[filename] = {x.get('account_id') for x in data if x.get('account_id')}
        return FILE_DATA_CACHE[filename], FILE_INDEX_CACHE[filename]


def _flush_to_disk(filename, data):
    try:
        with open(filename + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(filename + '.tmp', filename)
    except Exception:
        pass


def save_queue_worker():
    while True:
        task = SAVE_QUEUE.get()
        if task is None:
            break
        func, args, kwargs = task
        try:
            func(*args, **kwargs)
        except Exception:
            pass
        SAVE_QUEUE.task_done()


SAVER_THREAD = threading.Thread(target=save_queue_worker, daemon=True)
SAVER_THREAD.start()


def async_write(func, *args, **kwargs):
    SAVE_QUEUE.put((func, args, kwargs))


# ═══════════════════════════════════════════════════════════
#  CACHED DISK WRITERS
# ═══════════════════════════════════════════════════════════
def _save_normal_account_impl(account_data, region, is_ghost=False):
    try:
        filename = (os.path.join(GHOST_ACCOUNTS_FOLDER, "ghost.json") if is_ghost
                    else os.path.join(ACCOUNTS_FOLDER, f"accounts-{region}.json"))
        account_id = account_data.get("account_id", "N/A")
        data, index = get_cached_file_data(filename)
        if account_id not in index:
            entry = {
                'uid': account_data["uid"],
                'password': account_data["password"],
                'account_id': account_id,
                'name': account_data["name"],
                'region': "GHOST" if is_ghost else region,
                'open_id': account_data.get('open_id', ''),
                'server_url': account_data.get('server_url', ''),
                'account_ip': account_data.get('account_ip', ''),
                'date_created': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'thread_id': account_data.get('thread_id', 'N/A'),
                'game_version': GAME_VERSION,
            }
            with CACHE_LOCK:
                data.append(entry)
                index.add(account_id)
            _flush_to_disk(filename, data)
    except Exception:
        pass


def _save_rare_account_impl(account_data, rtype, reason, rscore, is_ghost=False):
    try:
        filename = (os.path.join(GHOST_RARE_FOLDER, "rare-ghost.json") if is_ghost
                    else os.path.join(RARE_ACCOUNTS_FOLDER,
                                      f"rare-{account_data.get('region', 'UNKNOWN')}.json"))
        account_id = account_data.get("account_id", "N/A")
        data, index = get_cached_file_data(filename)
        if account_id not in index:
            entry = {
                'uid': account_data["uid"],
                'password': account_data["password"],
                'account_id': account_id,
                'name': account_data["name"],
                'region': "GHOST" if is_ghost else account_data.get('region', 'UNKNOWN'),
                'rarity_type': rtype,
                'rarity_score': rscore,
                'reason': reason,
                'date_identified': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'jwt_token': account_data.get('jwt_token', ''),
                'thread_id': account_data.get('thread_id', 'N/A'),
            }
            with CACHE_LOCK:
                data.append(entry)
                index.add(account_id)
            _flush_to_disk(filename, data)
    except Exception:
        pass


def _save_couple_account_impl(acc1, acc2, reason, is_ghost=False):
    try:
        filename = (os.path.join(GHOST_COUPLES_FOLDER, "couples-ghost.json") if is_ghost
                    else os.path.join(COUPLES_ACCOUNTS_FOLDER,
                                      f"couples-{acc1.get('region', 'UNKNOWN')}.json"))
        couple_id = f"{acc1.get('account_id', 'N/A')}_{acc2.get('account_id', 'N/A')}"
        data, index = get_cached_file_data(filename)
        if couple_id not in index:
            entry = {
                'couple_id': couple_id,
                'account1': acc1,
                'account2': acc2,
                'reason': reason,
                'region': "GHOST" if is_ghost else acc1.get('region', 'UNKNOWN'),
                'date_matched': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            }
            with CACHE_LOCK:
                data.append(entry)
                index.add(couple_id)
            _flush_to_disk(filename, data)
    except Exception:
        pass


def _save_jwt_token_impl(account_data, jwt_token, region, is_ghost=False):
    try:
        filename = (os.path.join(GHOST_TOKENS_FOLDER, "tokens-ghost.json") if is_ghost
                    else os.path.join(TOKENS_FOLDER, f"tokens-{region}.json"))
        account_id = account_data.get("account_id", "N/A")
        data, index = get_cached_file_data(filename)
        if account_id not in index:
            entry = {
                'uid': account_data["uid"],
                'account_id': account_id,
                'jwt_token': jwt_token,
                'name': account_data["name"],
                'password': account_data["password"],
                'date_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'region': "GHOST" if is_ghost else region,
                'thread_id': account_data.get('thread_id', 'N/A'),
            }
            with CACHE_LOCK:
                data.append(entry)
                index.add(account_id)
            _flush_to_disk(filename, data)
    except Exception:
        pass


def _save_master_json_impl(account_data):
    global ALL_ACCOUNTS
    try:
        with FILE_LOCK:
            ALL_ACCOUNTS.append(account_data)
            tmp = CONFIG["output_file"] + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(ALL_ACCOUNTS, f, indent=2, ensure_ascii=False)
            os.replace(tmp, CONFIG["output_file"])
    except Exception:
        pass


def save_normal_account(account_data, region, is_ghost=False):
    async_write(_save_normal_account_impl, account_data, region, is_ghost)


def save_rare_account(account_data, rtype, reason, rscore, is_ghost=False):
    async_write(_save_rare_account_impl, account_data, rtype, reason, rscore, is_ghost)


def save_couple_account(acc1, acc2, reason, is_ghost=False):
    async_write(_save_couple_account_impl, acc1, acc2, reason, is_ghost)


def save_jwt_token(account_data, jwt_token, region, is_ghost=False):
    async_write(_save_jwt_token_impl, account_data, jwt_token, region, is_ghost)


def save_master_json(account_data):
    async_write(_save_master_json_impl, account_data)


# ═══════════════════════════════════════════════════════════
#  PRE-COMPILED REGEX FOR RARITY
# ═══════════════════════════════════════════════════════════
PATTERNS = {
    "R4": [r"(\d)\1{3,}", 3], "R3": [r"(\d)\1\1(\d)\2\2", 2],
    "S5": [r"(12345|23456|34567|45678|56789)", 4],
    "S4": [r"(0123|1234|2345|3456|4567|5678|6789|9876|8765|7654|6543|5432|4321|3210)", 3],
    "P6": [r"^(\d)(\d)(\d)\3\2\1$", 5], "P4": [r"^(\d)(\d)\2\1$", 3],
    "SPH": [r"(69|420|1337|007)", 4], "SPM": [r"(100|200|300|400|500|666|777|888|999)", 2],
    "QD": [r"(1111|2222|3333|4444|5555|6666|7777|8888|9999|0000)", 4],
    "MH": [r"^(\d{2,3})\1$", 3], "MM": [r"(\d{2})0\1", 2], "GD": [r"1618|0618", 3],
}
COMPILED_PATTERNS = {k: (re.compile(p), pts) for k, (p, pts) in PATTERNS.items()}

COUPLES_DATA = {}
COUPLES_LOCK = threading.Lock()


def check_rarity(account_data):
    account_id = account_data.get("account_id", "")
    if not account_id or account_id == "N/A":
        return False, None, None, 0
    score = 0
    patterns_found = []
    for ptype, (pattern, pts) in COMPILED_PATTERNS.items():
        if pattern.search(account_id):
            score += pts
            patterns_found.append(ptype)
    digits = [int(d) for d in account_id if d.isdigit()]
    if len(set(digits)) == 1 and len(digits) >= 4:
        score += 5
        patterns_found.append("UNIFORM")
    if len(digits) >= 4:
        diffs = [digits[i+1] - digits[i] for i in range(len(digits)-1)]
        if len(set(diffs)) == 1:
            score += 4
            patterns_found.append("ARITHMETIC")
    if len(account_id) <= 8 and account_id.isdigit() and int(account_id) < 1000000:
        score += 3
        patterns_found.append("LOW_ID")
    if score >= CONFIG["rarity_threshold"]:
        reason = f"ID:{account_id} | Score:{score} | {','.join(patterns_found)}"
        return True, "RARE", reason, score
    return False, None, None, score


def check_couple(account_data, thread_id):
    account_id = account_data.get("account_id", "")
    if not account_id or account_id == "N/A":
        return False, None, None
    with COUPLES_LOCK:
        for stored_id, stored in list(COUPLES_DATA.items()):
            stored_aid = stored.get('account_id', '')
            if not stored_aid:
                continue
            try:
                if abs(int(account_id) - int(stored_aid)) == 1:
                    partner = stored
                    del COUPLES_DATA[stored_id]
                    return True, f"Sequential: {account_id} & {stored_aid}", partner
            except Exception:
                pass
            if account_id == stored_aid[::-1]:
                partner = stored
                del COUPLES_DATA[stored_id]
                return True, f"Mirror: {account_id} & {stored_aid}", partner
        COUPLES_DATA[account_id] = {
            'uid': account_data.get('uid', ''),
            'account_id': account_id,
            'name': account_data.get('name', ''),
            'password': account_data.get('password', ''),
            'region': account_data.get('region', ''),
            'thread_id': thread_id,
            'timestamp': datetime.now().isoformat(),
        }
    return False, None, None


# ═══════════════════════════════════════════════════════════
#  STYLISH NAME GENERATION
# ═══════════════════════════════════════════════════════════
WRAPPING_PAIRS = [
    ('꧁', '꧂'), ('『', '』'), ('【', '】'), ('《', '》'), ('〈', '〉'),
    ('〔', '〕'), ('〖', '〗'), ('〘', '〙'), ('〚', '〛'), ('❬', '❭'),
    ('❮', '❯'), ('⦅', '⦆'), ('⟦', '⟧'), ('⟨', '⟩'), ('⫷', '⫸'),
]
SINGLE_SYMBOLS = [
    '☆', '★', '✧', '✦', '✩', '✪', '✫', '✬', '✭', '✮', '✯', '✰',
    '♡', '♥', '❤', '❥', '❦', '❧', 'ゝ', '々', '〆', '⁂', '※', '⁑',
    '→', '←', '↑', '↓', '↔', '↕', '➔', '➙', '➛', '➜', '➝', '➞',
]


def generate_exponent():
    exp_digits = {'0':'⁰','1':'¹','2':'²','3':'³','4':'⁴',
                  '5':'⁵','6':'⁶','7':'⁷','8':'⁸','9':'⁹'}
    num = random.randint(1, 9999)
    return ''.join(exp_digits[d] for d in f"{num:04d}")


def gen_password():
    return hashlib.sha256(
        ''.join(random.choice(string.ascii_letters + string.digits)
                for _ in range(32)).encode()
    ).hexdigest().upper()


def gen_nickname():
    """Always stylish — wrapping pair + optional symbol + superscript suffix."""
    prefix = CONFIG["nick_prefix"]
    max_len = CONFIG["nick_max_len"]

    wrapping = random.choice(WRAPPING_PAIRS)
    exponent = generate_exponent()
    use_symbol = random.random() < 0.4

    overhead = len(wrapping[0]) + len(wrapping[1]) + 1 + len(exponent)
    if use_symbol:
        overhead += 1

    avail = max_len - overhead
    if avail < 1:
        avail = 1

    base = prefix[:avail]
    if len(base) < avail:
        base += ''.join(random.choice(string.ascii_lowercase)
                        for _ in range(avail - len(base)))

    if use_symbol:
        sym = random.choice(SINGLE_SYMBOLS)
        return f"{wrapping[0]}{base}{sym}{wrapping[1]}_{exponent}".encode("utf-8")
    return f"{wrapping[0]}{base}{wrapping[1]}_{exponent}".encode("utf-8")


# ═══════════════════════════════════════════════════════════
#  CRYPTO HELPERS
# ═══════════════════════════════════════════════════════════
def enc_aes(data):
    return AES.new(AES_KEY, AES.MODE_CBC, AES_IV).encrypt(pad(data, AES.block_size))


def encode_f14(s):
    ks = [0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,
          0x30,0x30,0x30,0x30,0x32,0x30,0x31,0x37,
          0x30,0x30,0x30,0x30,0x30,0x32,0x30,0x31,
          0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30]
    return bytes(ord(c) ^ ks[i % len(ks)] for i, c in enumerate(s))


# ═══════════════════════════════════════════════════════════
#  PROTOBUF TYPEDEFS
# ═══════════════════════════════════════════════════════════
def _tf(t):
    return {'type': t, 'name': ''}


typedef_login = {
    '3':_tf('bytes'),'4':_tf('bytes'),'5':_tf('int'),
    '7':_tf('bytes'),'8':_tf('bytes'),'9':_tf('bytes'),
    '10':_tf('bytes'),'11':_tf('bytes'),'12':_tf('int'),
    '13':_tf('int'),'14':_tf('bytes'),'15':_tf('bytes'),
    '16':_tf('int'),'17':_tf('bytes'),'18':_tf('bytes'),
    '19':_tf('bytes'),'20':_tf('bytes'),'21':_tf('bytes'),
    '22':_tf('bytes'),'23':_tf('bytes'),'24':_tf('bytes'),
    '25':_tf('bytes'),'26':_tf('bytes'),'29':_tf('bytes'),
    '30':_tf('int'),'41':_tf('bytes'),'42':_tf('bytes'),
    '57':_tf('bytes'),'60':_tf('int'),'61':_tf('int'),
    '62':_tf('int'),'64':_tf('int'),
    '65':_tf('int'),'66':_tf('int'),'67':_tf('int'),
    '73':_tf('int'),'74':_tf('bytes'),'76':_tf('int'),
    '77':_tf('bytes'),'78':_tf('int'),'79':_tf('int'),
    '81':_tf('bytes'),'83':_tf('bytes'),'85':_tf('int'),
    '86':_tf('bytes'),'87':_tf('int'),'88':_tf('int'),
    '90':_tf('bytes'),'91':_tf('bytes'),
    '92':_tf('int'),'93':_tf('bytes'),'94':_tf('bytes'),
    '95':_tf('int'),
    '96':_tf('bytes'),
    '97':_tf('int'),
    '99':_tf('bytes'),'100':_tf('bytes'),'102':_tf('bytes'),
    '104':_tf('int'),'105':_tf('int'),'106':_tf('bytes'),
    '107':_tf('bytes'),
}
typedef_reg = {
    '1':_tf('bytes'),'2':_tf('bytes'),'3':_tf('bytes'),
    '5':_tf('int'),'6':_tf('int'),'7':_tf('int'),
    '13':_tf('int'),'14':_tf('bytes'),'15':_tf('bytes'),
    '16':_tf('int'),'20':_tf('bytes'),'21':_tf('int'),
    '22':_tf('bytes'),
}
typedef_newbie = {'1':_tf('int'),'2':_tf('int'),'3':_tf('int')}

FIELD_22 = bytes.fromhex(
    "4747524501010100620200001052aa0d669c6a368f08338060d2ee0690053af84a41edcd3558556ec10f24f4"
    "6c93ac64ca41a16732c46a2cb071246a79b8929032f9e1b6f4ef331bd53cabf29b09b97349a46e9863c0314e"
    "1a0d80819fef8aabf03876b3d037db354a7ccb5c1bce96411fb3753f6f50e44c69c4ed617fa30efb8ffc0517"
    "ff2f636739be1f304d999cfd6fd48bf69454199794c3dc88f55a4bdbd66534d5a061359cdfd1fb680cd37918"
    "df9fdb3cf7d80067b0a3506c90063cf62b2ccec11e23913a2fd7c4ef091331967bb518a5ad1e551146b90821"
    "be800883abadde39d6c80a5d798611466c748f075481806c5842ce45e6bd4e3368ec08fe2ec41ceb880cd862"
    "49eb71693f79f0bccf9e590c3fae12519fe08c7a1905d0927690109e0df28574bb14847225db1a59230e6662"
    "ed7730e15ff9a6c815cb41b420edeada735a4b03e181037c37c2c850257311df2f07b0a56e759372cbd0268e"
    "3f13a292ee4373e38ab5096e0342a5e0d7fec6da2bbc265d74baadd2b24ee4f74862f82c21d6694bac53f8ce"
    "80312a30068a6276a641c19b11d0305c6fe2f531ac7de578b29f543697f5c73663e6f23aa15277b6122dcd4d"
    "4171e38f9ac0b173f39c58416a16c5c1f4a35acd065ce78f449cf538a249339e763272d458e4ed86c976591a"
    "9c066b3a37111e44091eb6b5a795249f3e5145db022a6055f2cc675936391312f688f89627845df222a91156"
    "555225be36f9714a0ba50246d0f003bda3c9c1292ab73b4f79635ddd023218eda93a302d79e023404c143965"
    "44a930b98ed54771aca7fec10d095587685b473e81a9619764fad9256529dcd6e911f4f4629612287d4ee3ec"
    "5389f6ec4ec020b0e2aac017232a9197be9e46239ce690fe5d4872b2e98e651510c971667f3aca8b59f3e9d5"
    "0e43"
)

FFI_APK_PATH  = f"/data/app/~~ln8dFa29BUuPBtG4A-WwXQ==/{CLIENT_PKG}-tXx7bnxvKbykwJzwnEHs2Q=="
FFI_LIB_PATH  = FFI_APK_PATH + "/lib/arm64"
FFI_BASE_PATH = FFI_APK_PATH + "/base.apk"
FFI_APK_HASH  = "b8e0cd5e295eee42f5860d3c86e483dd"
FFI_FIELD_94  = ("KqsHT+PFj/2sTPjf+unI9C5rnnStUzOFVqOADw9TI8tgL2bTnmzrBM/dEzyqy4Bt"
                 "AVua+w9mgLRIMrjXa67/qXm0pz5uQWsxC6sd8Um7OmMNHRmy")
FFI_HOTUPDATE = ("https://dl-bs.ggpolarbear.com/live/ABHotUpdates/"
                 "|https://core-bs.ggpolarbear.com/live/ABHotUpdates/"
                 "|ac2c27398b1d5d95a4b6b6e04fa94066")
FFI_FIELD_107 = "1.7808b26c4b1c200c"
FFI_FIELD_57  = "7428b253defc164018c604a1ebbfebdf"
FFI_JSON_ETC2 = '{"cur_rate":[60,45,90],"support_etc2":false}'
FFI_FIELD_102 = "4455414f055f5f0336"
FFI_DEFAULT_IP = "103.109.214.50"


# ═══════════════════════════════════════════════════════════
#  HEADERS
# ═══════════════════════════════════════════════════════════
HEADERS_MSDK = {
    "User-Agent": "GarenaMSDK/4.0.44(ASUS_AI2501_B ;Android 12;en;US;app 2.132.1 2019118525;)",
    "Content-Type": "application/json; charset=utf-8",
    "Connection": "keep-alive",
}
HEADERS_LOGINBP = {
    'Host': 'loginbp.ppmainecoonghj.com',
    'User-Agent': 'UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)',
    'Accept': '*/*', 'Accept-Encoding': 'deflate, gzip',
    'Authorization': 'Bearer', 'X-GA': 'v1 1',
    'ReleaseVersion': RELEASE_VER,
    'Content-Type': 'application/x-www-form-urlencoded',
    'X-Unity-Version': '2018.4.12f1',
}


def make_login_headers(region, is_ghost=False):
    base = get_major_base(region, is_ghost)
    hdr = dict(HEADERS_LOGINBP)
    hdr["Host"] = base
    hdr["X-GA-SV"] = str(int(time.time()))
    return hdr, base


# ═══════════════════════════════════════════════════════════
#  GLOBAL SESSION
# ═══════════════════════════════════════════════════════════
GLOBAL_SESSION = None
SESSION_LOCK = threading.Lock()


def get_session():
    global GLOBAL_SESSION
    if GLOBAL_SESSION is None:
        with SESSION_LOCK:
            if GLOBAL_SESSION is None:
                s = requests.Session()
                s.verify = False
                adapter = HTTPAdapter(
                    pool_connections=POOL_CONN,
                    pool_maxsize=POOL_MAX,
                    max_retries=0,
                    pool_block=False,
                )
                s.mount("https://", adapter)
                s.mount("http://", adapter)
                GLOBAL_SESSION = s
    return GLOBAL_SESSION


# ═══════════════════════════════════════════════════════════
#  PROXY MANAGER — DIRECT ONLY
# ═══════════════════════════════════════════════════════════
def load_proxies():
    global PROXIES, CURRENT_PROXY
    PROXIES = [None]
    CURRENT_PROXY = None


def get_proxy():
    return None


def cooldown(p, sec):
    return


# ═══════════════════════════════════════════════════════════
#  PROTOBUF DECODE HELPERS
# ═══════════════════════════════════════════════════════════
def _decode_pb_minimal(data):
    result = {}
    offset = 0
    n = len(data)
    while offset < n:
        tag = 0
        shift = 0
        while offset < n:
            b = data[offset]; offset += 1
            tag |= (b & 0x7F) << shift
            if not (b & 0x80):
                break
            shift += 7
            if shift > 35:
                return result
        if tag == 0:
            break
        field = tag >> 3
        wt = tag & 0x7
        if wt == 0:
            val = 0; shift = 0
            while offset < n:
                b = data[offset]; offset += 1
                val |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
                if shift > 63:
                    return result
            result[field] = val
        elif wt == 2:
            length = 0; shift = 0
            while offset < n:
                b = data[offset]; offset += 1
                length |= (b & 0x7F) << shift
                if not (b & 0x80):
                    break
                shift += 7
                if shift > 28:
                    return result
            if length > n - offset:
                break
            value = data[offset:offset+length]; offset += length
            try:
                result[field] = value.decode('utf-8')
            except UnicodeDecodeError:
                result[field] = value
        elif wt == 5:
            offset += 4
        elif wt == 1:
            offset += 8
        else:
            break
    return result


def _extract_login_fields(raw):
    best = {}
    best_score = -1
    for off in [0, 4, 8, 12, 16, 20, 24, 32, 48, 64, 80, 96, 128]:
        if off >= len(raw):
            continue
        try:
            fields = _decode_pb_minimal(raw[off:])
        except Exception:
            continue
        if not fields:
            continue
        score = len(fields)
        if 8 in fields:  score += 100
        if 10 in fields: score += 50
        if score > best_score:
            best = fields
            best_score = score
    return best


def _extract_jwt_text(raw_text):
    if not raw_text:
        return ""
    j = raw_text.find("eyJ")
    if j == -1:
        return ""
    m = re.match(r'eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+', raw_text[j:])
    return m.group(0) if m else ""


# ═══════════════════════════════════════════════════════════
#  LOGIN META BUILDER
# ═══════════════════════════════════════════════════════════
def _build_login_meta(open_id, access_token, region="BD",
                      for_get_login=False, account_ip=None):
    region_upper = (region or "BD").upper()
    lang_code    = REGION_LANG.get(region_upper, "bn")

    if not account_ip:
        account_ip = (FFI_DEFAULT_IP if region_upper == "BD"
                      else random.choice(INDIAN_IPS))

    meta = {
        3:  datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S").encode(),
        4:  b"free fire",
        5:  1,
        7:  GAME_VERSION.encode(),
        8:  b"Android OS 15 / API-35 (AP3A.240617.008/T.R4T2.24e2a71-650ec)",
        9:  b"Handheld",
        10: b"airtel now cirkle",
        11: b"WIFI",
        12: 1666, 13: 750, 14: b"360",
        15: b"ARM64 FP ASIMD AES | 2000 | 8",
        16: 7723,
        17: b"Mali-G52 MC2",
        18: b"OpenGL ES 3.2 v1.r49p1-03bet0.19498e0ae1d5dac223383c39a2e58f04",
        19: f"Google|{uuid.uuid4()}".encode(),
        20: account_ip.encode(),
        21: lang_code.encode(),
        22: open_id.encode(),
        23: b"8",
        24: b"Handheld",
        25: b"realme RMX3710",
        26: region_upper.encode(),
        29: access_token.encode(),
        30: 1,
        41: b"airtel now cirkle",
        42: b"WIFI",
        57: FFI_FIELD_57.encode(),
        60: 225554, 61: 155321, 62: 733, 64: 155845,
        65: 225554, 66: 155845, 67: 225554,
        73: 2,
        74: FFI_LIB_PATH.encode(),
        76: 1,
        77: (FFI_APK_HASH + "|" + FFI_BASE_PATH).encode(),
        78: 3, 79: 2,
        81: b"64",
        83: APP_VERSION_CODE.encode(),
        85: 3,
        86: b"OpenGLES2",
        87: 8191, 88: 8,
        92: 9754,
        93: b"android",
        94: FFI_FIELD_94.encode(),
        95: 111207,
        96: FFI_JSON_ETC2.encode(),
        97: 1,
        99: b"4",
        100: b"4",
        102: FFI_FIELD_102.encode(),
        104: 52972, 105: 1,
        106: FFI_HOTUPDATE.encode(),
        "107": FFI_FIELD_107.encode(),
    }

    if for_get_login:
        city, state = REGION_CITY.get(region_upper, (b"Dhaka", b"DHA"))
        meta[85] = 1
        meta[90] = city
        meta[91] = state
        meta[99] = b"0"

    return meta


def _build_get_login_headers(jwt_token, base):
    return {
        'User-Agent': 'UnityPlayer/2018.4.12f1',
        'Content-Type': 'application/x-www-form-urlencoded',
        'Authorization': f'Bearer {jwt_token}',
        'ReleaseVersion': RELEASE_VER,
        'X-GA': 'v1 1',
        'X-GA-SV': str(int(time.time())),
        'X-Unity-Version': '2018.4.12f1',
    }


def choose_region_bind(region, jwt_token, base):
    try:
        region_upper = (region or "IND").upper()
        region_code = "RU" if region_upper == "CIS" else region_upper
        payload_bytes = bytes([0x0A, len(region_code)]) + region_code.encode()
        encrypted_data = enc_aes(payload_bytes)
        headers = _build_get_login_headers(jwt_token, base)
        session = get_session()
        r = session.post(
            f"https://{base}/ChooseRegion",
            data=encrypted_data, headers=headers,
            verify=False, timeout=HTTP_TIMEOUT,
        )
        return r.status_code == 200
    except Exception:
        return False


def get_login_data(open_id, access_token, jwt_token, server_url,
                   region="BD", account_ip=None):
    if not server_url:
        return False
    try:
        base_url = server_url.strip().rstrip("/")
        if not base_url.startswith("http"):
            base_url = f"https://{base_url}"
        url = base_url + "/GetLoginData"
        meta = _build_login_meta(open_id, access_token, region,
                                 for_get_login=True, account_ip=account_ip)
        payload = enc_aes(blackboxprotobuf.encode_message(meta, typedef_login))
        headers = _build_get_login_headers(jwt_token, base_url)
        r = get_session().post(url, data=payload, headers=headers,
                               verify=False, timeout=HTTP_TIMEOUT)
        return r.status_code == 200
    except Exception:
        return False


# ═══════════════════════════════════════════════════════════
#  REGISTRATION FLOW  (⏳ expiry-gated)
# ═══════════════════════════════════════════════════════════
def register_one(worker_id, region="BD", is_ghost=False):
    global TOTAL, SUCCESS_COUNTER

    # ⏳ Expiry gate — hard stop before any work
    if _remaining_seconds() <= 0:
        _trigger_expiry()

    session = get_session()

    hdr, base = make_login_headers(region, is_ghost)
    url_login    = f"https://{base}/MajorLogin"
    url_register = f"https://{base}/MajorRegister"
    url_newbie   = f"https://{base}/ChooseNewbieChoice"

    region_upper = (region or "BD").upper()
    lang_code    = REGION_LANG.get(region_upper, "bn")
    is_br_or_ghost = is_ghost or region_upper == "BR"

    if region_upper == "BD":
        account_ip = random.choice(BD_IPS)
    else:
        account_ip = random.choice(INDIAN_IPS)

    for attempt in range(1, MAX_RETRIES + 1):
        if EXIT_FLAG:
            return None
        # ⏳ Expiry check at each attempt
        if _remaining_seconds() <= 0:
            _trigger_expiry()
        try:
            password = gen_password()
            reg_body = json.dumps(
                {"app_id": APP_ID, "client_type": 2, "password": password, "source": 2},
                separators=(",", ":")
            )
            reg_sig = hmac.new(MAIN_KEY, reg_body.encode(), hashlib.sha256).hexdigest()

            r = session.post(URL_GUEST_REGISTER,
                             headers={**HEADERS_MSDK, "Authorization": "Signature " + reg_sig},
                             data=reg_body, verify=False,
                             timeout=HTTP_TIMEOUT)

            if r.status_code == 429:
                time.sleep(PROXY_COOLDOWN_429); continue
            if r.status_code == 503:
                time.sleep(PROXY_COOLDOWN_503); continue
            if r.status_code != 200:
                raise Exception(f"reg HTTP {r.status_code}")

            uid = r.json()["data"]["uid"]

            dev_id = f"02-{uuid.uuid4()}"
            grant_body = {
                "client_id": APP_ID, "client_secret": CLIENT_SECRET,
                "client_type": 2, "device_id": dev_id, "password": password,
                "response_type": "token", "uid": int(uid),
            }
            r2 = session.post(URL_TOKEN_GRANT, headers=HEADERS_MSDK,
                              json=grant_body, verify=False,
                              timeout=HTTP_TIMEOUT)
            if r2.status_code != 200:
                raise Exception(f"grant HTTP {r2.status_code}")
            gd = r2.json()["data"]
            access_token = gd["access_token"]
            open_id      = gd["open_id"]

            nick = gen_nickname()
            reg_msg = {
                '1': nick, '2': access_token.encode(), '3': open_id.encode(),
                '5': 102000007, '6': 4, '7': 1, '13': 1,
                '14': encode_f14(open_id), '15': lang_code.encode(),
                '16': 2, '20': GAME_VERSION.encode(), '21': 1, '22': FIELD_22,
            }
            rr = session.post(url_register, headers=hdr,
                              data=enc_aes(blackboxprotobuf.encode_message(reg_msg, typedef_reg)),
                              verify=False, timeout=HTTP_TIMEOUT)
            if rr.status_code != 200:
                raise Exception(f"majorreg HTTP {rr.status_code}")
            res, _ = blackboxprotobuf.decode_message(rr.content)
            account_id = None
            if isinstance(res, dict):
                account_id = res.get('3') or res.get(b'3')
            if not account_id:
                raise Exception("no account_id from MajorRegister")

            jwt_token = ""
            server_url = ""
            for _ in range(3):
                login_meta = _build_login_meta(open_id, access_token, region,
                                               account_ip=account_ip)
                login_enc = enc_aes(blackboxprotobuf.encode_message(login_meta, typedef_login))
                r_login = session.post(url_login, headers=hdr, data=login_enc,
                                       verify=False, timeout=HTTP_TIMEOUT)
                if r_login.status_code == 200:
                    lf = _extract_login_fields(r_login.content)
                    jwt_token  = lf.get(8) or _extract_jwt_text(r_login.text) or ""
                    server_url = lf.get(10) or ""
                    if jwt_token:
                        break
                time.sleep(0.6)

            if not jwt_token:
                raise Exception("no JWT from MajorLogin")

            if not server_url and not is_br_or_ghost:
                bound = choose_region_bind(region, jwt_token, base)
                if not bound:
                    raise Exception("ChooseRegion API failed")
                time.sleep(1.0)
                for _ in range(3):
                    login_meta = _build_login_meta(open_id, access_token, region,
                                                   account_ip=account_ip)
                    login_enc = enc_aes(blackboxprotobuf.encode_message(login_meta, typedef_login))
                    r_login2 = session.post(url_login, headers=hdr, data=login_enc,
                                            verify=False, timeout=HTTP_TIMEOUT)
                    if r_login2.status_code == 200:
                        lf2 = _extract_login_fields(r_login2.content)
                        jwt_token2  = lf2.get(8) or _extract_jwt_text(r_login2.text) or ""
                        server_url2 = lf2.get(10) or ""
                        if server_url2:
                            jwt_token  = jwt_token2 or jwt_token
                            server_url = server_url2
                            break
                    time.sleep(0.8)

            if not is_br_or_ghost and not server_url:
                raise Exception("region bind failed (server_url missing)")

            gl_ok = False
            if server_url:
                try:
                    gl_ok = get_login_data(open_id, access_token, jwt_token,
                                           server_url, region, account_ip)
                except Exception:
                    gl_ok = False

            try:
                session.post(url_newbie, headers=hdr,
                             data=enc_aes(blackboxprotobuf.encode_message(
                                 {'1': int(account_id), '2': 2, '3': 3}, typedef_newbie)),
                             verify=False, timeout=HTTP_TIMEOUT)
            except Exception:
                pass

            with COUNTER_LOCK:
                TOTAL += 1
                idx = TOTAL
                SUCCESS_COUNTER += 1
                current = SUCCESS_COUNTER

            nick_str = nick.decode('utf-8', errors='ignore')
            acc = {
                "uid":          str(uid),
                "password":     str(password),
                "name":         nick_str,
                "account_id":   str(account_id),
                "open_id":      open_id,
                "access_token": access_token,
                "jwt_token":    jwt_token,
                "region":       "GHOST" if is_ghost else region,
                "server_url":   server_url,
                "account_ip":   account_ip,
                "status":       "registered",
                "get_login":    "ok" if gl_ok else "skip",
                "game_version": GAME_VERSION,
                "thread_id":    worker_id,
            }

            save_master_json(acc)
            save_normal_account(acc, region, is_ghost)
            if jwt_token:
                save_jwt_token(acc, jwt_token, region, is_ghost)

            is_rare, rtype, reason, rscore = check_rarity(acc)
            if is_rare:
                global RARE_COUNTER
                with LOCK:
                    RARE_COUNTER += 1
                save_rare_account(acc, rtype, reason, rscore, is_ghost)

            is_couple, creason, partner = check_couple(acc, worker_id)
            if is_couple and partner:
                global COUPLES_COUNTER
                with LOCK:
                    COUPLES_COUNTER += 1
                save_couple_account(acc, partner, creason, is_ghost)

            gl_badge = f"{Fore.LIGHTGREEN_EX}✓GL{Fore.RESET}" if gl_ok else f"{Style.DIM}GL{Style.RESET_ALL}"
            rare_tag = f"{Fore.LIGHTYELLOW_EX}★RARE{Fore.RESET}" if is_rare else ""
            couple_tag = f"{Fore.LIGHTMAGENTA_EX}♡CP{Fore.RESET}" if is_couple else ""
            with PRINT_LOCK:
                line = (
                    f"{Style.DIM}[{time.strftime('%H:%M:%S')}]{Style.RESET_ALL} "
                    f"{get_random_color()}{Style.BRIGHT}#{current:04d}{Style.RESET_ALL} "
                    f"{Fore.LIGHTGREEN_EX}{Style.BRIGHT}{nick_str[:16]:<16}{Style.RESET_ALL} "
                    f"{Style.DIM}uid={Style.RESET_ALL}{Fore.WHITE}{uid}{Style.RESET_ALL} "
                    f"{Style.DIM}acc={Style.RESET_ALL}{Fore.LIGHTMAGENTA_EX}{account_id}{Style.RESET_ALL} "
                    f"{Fore.LIGHTCYAN_EX}{acc['region']}{Style.RESET_ALL} "
                    f"{gl_badge} {rare_tag} {couple_tag}"
                )
                print(line, flush=True)

            return acc

        except requests.exceptions.Timeout:
            with PRINT_LOCK:
                print(f"{Style.DIM}[{time.strftime('%H:%M:%S')}]{Style.RESET_ALL} "
                      f"{Fore.YELLOW}⟳ W{worker_id:02d} timeout ({attempt}/{MAX_RETRIES}){Style.RESET_ALL}",
                      flush=True)
            time.sleep(FAIL_WAIT)
        except Exception as e:
            with PRINT_LOCK:
                print(f"{Style.DIM}[{time.strftime('%H:%M:%S')}]{Style.RESET_ALL} "
                      f"{Fore.RED}✕ W{worker_id:02d} {str(e)[:80]}{Style.RESET_ALL}",
                      flush=True)
            time.sleep(FAIL_WAIT)

    return None




def generate_accounts(count=10, threads=5, region="IND"):
    """Generate `count` accounts for IND region using thread pool.
    Returns list of account dicts.
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed
    accounts = []
    lock = threading.Lock()
    
    def worker(wid):
        return register_one(wid, region=region, is_ghost=False)
    
    with ThreadPoolExecutor(max_workers=threads) as ex:
        futures = [ex.submit(worker, i+1) for i in range(count)]
        for fut in as_completed(futures):
            try:
                acc = fut.result()
                if acc:
                    with lock:
                        accounts.append(acc)
            except Exception as e:
                print(f"gen error: {e}", file=sys.stderr)
    return accounts

if __name__ == "__main__":
    accs = generate_accounts(2)
    print(json.dumps(accs, indent=2))
