import QtBind
from threading import Timer
from phBot import *
import os
import phBotChat
import time
import sqlite3
import glob
import urllib.request
import ssl
import re
import json
import random
import math
import webbrowser

# ============================================================
# ============================================================
Plugin = 'BetterTraining'
PluginVersion = '1.03'

# ============================================================
# Globals
# ============================================================
enabled = False
solo = False
random_area = False
dont_change_back_to_lower_spots = False
last_assigned_spot_level = None
update_available = False
latest_online_version = ''
members = 8
levelOffset = 0
spots = []
spots_by_section = {'Spots': []}
spot_mode = 'global'
cached_db_path = None
client_db3_cache = {}
hometown_master_check = None
use_monstername_as_name = False
use_mob_level = False

# Character specific settings
character_settings = {}
loading_character_settings = False
current_character = None
hometown_enabled = False
buy_items_enabled = False
buy_keep_town_gold_enabled = False
BUY_GOLD_THRESHOLD = 0

# Area change state
area_change_pending = False
pending_area = None
area_change_timer = None
area_change_stage = 0
area_change_start_time = 0.0
last_spot_check = 0.0
# 1 = local STOP -> delay 1
# 2 = local CHANGE AREA/RANGE -> delay 2
# 3 = local START done -> chat STOP -> delay 1
# 4 = forced town return -> wait 10000 ms -> local START
# 5 = chat SETPOS/SETRADIUS -> delay 2
area_change_death_remaining = None
DEATH_WAIT_TIMEOUT = 30
RETURN_TO_TOWN_START_DELAY = 10  # seconds

# Chat Control integration
xcontrol_enabled = False
xcontrol_stop_command = 'STOP'
xcontrol_stop_delay_ms = 1000
xcontrol_setpos_command = 'SETPOS x% y% r% z%'
xcontrol_setrange_command = 'SETRADIUS %Range'
xcontrol_start_delay_ms = 1000
xcontrol_start_command = 'START'

CONFIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'BetterTraining')
if not os.path.exists(CONFIG_DIR):
    _alt_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Bettertraining')
    if os.path.exists(_alt_dir):
        CONFIG_DIR = _alt_dir

OLD_CONFIG_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    Plugin + '_Config.txt'
)
SPOTS_FILE = os.path.join(CONFIG_DIR, 'Spots.txt')
CONFIG_FILE = SPOTS_FILE

def get_character_config_path(char_key):
    if not char_key:
        return None
    safe_name = re.sub(r'[\\/*?:"<>|]', '_', str(char_key).strip())
    return os.path.join(CONFIG_DIR, '%s.txt' % safe_name)

# ============================================================
# GUI Tab 1
# ============================================================
tab1 = QtBind.init(__name__, Plugin)

x = -1
y = 0

lbl_version_x = 510
lbl_version = QtBind.createLabel(tab1, '                                              Version: v' + PluginVersion + ('\u00A0' * 150), lbl_version_x, -2)
btn_update_github = QtBind.createButton(tab1, 'btn_update_github_clicked', ' ⬇ Update Now from Github ', 564, -2000)

def btn_update_github_clicked():
    global update_available, latest_online_version, lbl_version_x
    url = "https://raw.githubusercontent.com/chefkoch1837/phBot/main/BetterTraining.py?t=" + str(int(time.time()))
    log('%s: Downloading update from GitHub...' % Plugin)
    lbl_version_x = 420
    QtBind.move(tab1, lbl_version, lbl_version_x, -2)
    QtBind.setText(tab1, lbl_version, '<font color="orange"><b>Downloading update...</b></font>')
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=10, context=ctx) as response:
            new_code = response.read().decode('utf-8')

        if "Plugin = 'BetterTraining'" not in new_code or "PluginVersion" not in new_code:
            log('%s: Update aborted: Downloaded file seems invalid or incomplete!' % Plugin)
            QtBind.move(tab1, lbl_version, lbl_version_x, -2)
            QtBind.setText(tab1, lbl_version, '<font color="red"><b>Update failed: Invalid file!</b></font>')
            return

        current_file = os.path.abspath(__file__)
        temp_path = current_file + '.tmp'
        with open(temp_path, 'w', encoding='utf-8') as f:
            f.write(new_code)
        os.replace(temp_path, current_file)

        update_available = False
        QtBind.move(tab1, btn_update_github, 564, -2000)
        target_ver = latest_online_version if latest_online_version else 'latest'
        success_msg = '<font color="green"><b>Updated to v%s! Reload plugins in phBot.</b></font>' % target_ver
        QtBind.move(tab1, lbl_version, lbl_version_x, -2)
        QtBind.setText(tab1, lbl_version, success_msg)
        log('%s: Successfully updated to v%s! Please click "Reload" in the phBot Plugins tab.' % (Plugin, target_ver))
    except Exception as ex:
        log('%s: Update failed: %s' % (Plugin, ex))
        QtBind.move(tab1, lbl_version, lbl_version_x, -2)
        QtBind.setText(tab1, lbl_version, '<font color="red"><b>Update error! Check log.</b></font>')

lbl_enable = QtBind.createLabel(
    tab1,
    '<b>Enable Spot Changer</b>',
    x + 25,
    y + 6
)
checkEnable = QtBind.createCheckBox(
    tab1,
    'checkEnable_clicked',
    '',
    x - 2,
    y
)

checkSolo = QtBind.createCheckBox(
    tab1,
    'checkSolo_clicked',
    'Solo',
    x - 2,
    y + 18
)

# ============================================================
# Spot Editor
# ============================================================
y = 57

lbl_race = QtBind.createLabel(tab1, 'Race:', x + 3, y)
comboRace = QtBind.createCombobox(
    tab1,
    x + 45,
    y - 3,
    80,
    20
)
QtBind.append(tab1, comboRace, 'All')
QtBind.append(tab1, comboRace, 'Europe')
QtBind.append(tab1, comboRace, 'Chinese')

y += 21
lbl_level = QtBind.createLabel(tab1, 'Level:', x + 3, y)
editLevel = QtBind.createLineEdit(
    tab1,
    '1',
    x + 45,
    y - 3,
    80,
    20
)
checkMobLevel = QtBind.createCheckBox(
    tab1,
    'useMobLevel_clicked',
    'Use Mob Lvl',
    x + 122,
    y - 5
)

y += 21
lbl_name = QtBind.createLabel(tab1, 'Name:', x + 3, y)
editName = QtBind.createLineEdit(
    tab1,
    '',
    x + 45,
    y - 3,
    80,
    20
)
checkMonsterName = QtBind.createCheckBox(
    tab1,
    'useMonsterName_clicked',
    'Use Mobname',
    x + 122,
    y - 5
)

y += 21
lbl_range = QtBind.createLabel(tab1, 'Range:', x + 3, y)
editRange = QtBind.createLineEdit(
    tab1,
    '75',
    x + 45,
    y - 3,
    80,
    20
)

y += 21
buttonAdd = QtBind.createButton(
    tab1,
    'addSpot_clicked',
    'Add Current Position',
    x,
    y
)

buttonDelete = QtBind.createButton(
    tab1,
    'deleteSpot_clicked',
    'Delete Selected',
    x + 125,
    y
)

# ============================================================
# Spot List
# ============================================================
listX = 230
listY = 5

lbl_spots = QtBind.createLabel(
    tab1,
    '<b>Spots:</b>',
    listX,
    listY
)

checkGlobalSpots = QtBind.createCheckBox(
    tab1,
    'checkGlobalSpots_clicked',
    'Global Spots',
    listX - 5,
    listY + 13
)

checkServerSpots = QtBind.createCheckBox(
    tab1,
    'checkServerSpots_clicked',
    'Server based Spots',
    listX + 90,
    listY + 13
)

spotList = QtBind.createList(
    tab1,
    listX - 5,
    listY + 35,
    495,
    148
)

checkRandomArea = QtBind.createCheckBox(
    tab1,
    'checkRandomArea_clicked',
    'Take random trainingsarea on change otherwise first will be taken',
    listX - 5,
    listY + 182
)

checkNoDownlevel = QtBind.createCheckBox(
    tab1,
    'checkNoDownlevel_clicked',
    'Dont change back to lower spots',
    listX - 5,
    listY + 203
)

btn_view_map = QtBind.createButton(
    tab1,
    'btn_view_map_clicked',
    ' 🗺 Show on xSROMap ',
    589,
    listY + 185
)

# ============================================================
# Action Buttons (Walk, Stop, Refresh Spots)
# ============================================================
settingsY = 166

btn_walk = QtBind.createButton(tab1, 'btn_walk_clicked', '   Walk to Position     ', 0, settingsY - 3)
btn_stop = QtBind.createButton(tab1, 'btn_stop_clicked', '        Stop         ', 125, settingsY - 3)

settingsY += 23
lbl_members = QtBind.createLabel(
    tab1,
    'Party Members:',
    3,
    settingsY
)

editMembers = QtBind.createLineEdit(
    tab1,
    '8',
    85,
    settingsY - 3,
    30,
    20
)

btn_refresh_spots = QtBind.createButton(
    tab1,
    'btn_refresh_spots_clicked',
    '   Reload List    ',
    125,
    settingsY - 3
)

settingsY += 23
lbl_level_offset = QtBind.createLabel(
    tab1,
    'Level Offset:',
    3,
    settingsY
)

editLevelOffset = QtBind.createLineEdit(
    tab1,
    '0',
    85,
    settingsY - 3,
    30,
    20
)

btn_spot_manager = QtBind.createButton(
    tab1,
    'btn_spot_manager_clicked',
    'Spot Manager  ',
    125,
    settingsY - 3
)

# ============================================================
# Chat Control Spot Change
# ============================================================
chatY = 251
lbl_xcontrol_title = QtBind.createLabel(tab1, 'Send spot change command via party chat.   Variables( Y= %y / X= %x / Z= %z / Region= %r / Range= %Range )', x + 25, chatY + 6)
checkXControl = QtBind.createCheckBox(
    tab1,
    'checkXControl_clicked',
    '',
    x - 2,
    chatY
)

lbl_xcontrol_stop = QtBind.createLabel(tab1, 'Stop Bot Command', x + 8, chatY + 25)
editXControlStop = QtBind.createLineEdit(
    tab1,
    'STOP',
    x,
    chatY + 40,
    110,
    20
)

lbl_xcontrol_delay1 = QtBind.createLabel(tab1, 'Delay (ms)', x + 115, chatY + 25)
editXControlDelay1 = QtBind.createLineEdit(
    tab1,
    '1000',
    x + 113,
    chatY + 40,
    60,
    20
)

lbl_xcontrol_setpos = QtBind.createLabel(tab1, 'Spot change Command', x + 205, chatY + 25)
editXControlSetPos = QtBind.createLineEdit(
    tab1,
    'SETPOS x% y% r% z%',
    x + 176,
    chatY + 40,
    185,
    20
)

lbl_xcontrol_setrange = QtBind.createLabel(tab1, 'Range change Command', x + 390, chatY + 25)
editXControlSetRange = QtBind.createLineEdit(
    tab1,
    'SETRADIUS %Range',
    x + 365,
    chatY + 40,
    185,
    20
)

lbl_xcontrol_delay2 = QtBind.createLabel(tab1, 'Delay (ms)', x + 558, chatY + 25)
editXControlDelay2 = QtBind.createLineEdit(
    tab1,
    '1000',
    x + 555,
    chatY + 40,
    60,
    20
)

lbl_xcontrol_start = QtBind.createLabel(tab1, 'Start Bot Command', x + 622, chatY + 25)
editXControlStart = QtBind.createLineEdit(
    tab1,
    'START',
    x + 620,
    chatY + 40,
    98,
    20
)

buttonSaveXControl = QtBind.createButton(
    tab1,
    'saveXControl_clicked',
    'Save',
    x + 722,
    chatY + 38
)

main_view_widgets = [
    (lbl_version, 510, -2),
    (lbl_enable, x + 25, 0 + 6),
    (checkEnable, x - 2, 0),
    (checkSolo, x - 2, 0 + 18),
    (lbl_race, x + 3, 57),
    (comboRace, x + 45, 57 - 3),
    (lbl_level, x + 3, 78),
    (editLevel, x + 45, 78 - 3),
    (checkMobLevel, x + 122, 78 - 5),
    (lbl_name, x + 3, 99),
    (editName, x + 45, 99 - 3),
    (checkMonsterName, x + 122, 99 - 5),
    (lbl_range, x + 3, 120),
    (editRange, x + 45, 120 - 3),
    (buttonAdd, x, 141),
    (buttonDelete, x + 125, 141),
    (lbl_spots, listX, listY),
    (checkGlobalSpots, listX - 5, listY + 13),
    (checkServerSpots, listX + 90, listY + 13),
    (spotList, listX - 5, listY + 35),
    (checkRandomArea, listX - 5, listY + 182),
    (checkNoDownlevel, listX - 5, listY + 203),
    (btn_view_map, 589, listY + 185),
    (btn_walk, 0, 166 - 3),
    (btn_stop, 125, 166 - 3),
    (lbl_members, 3, 189),
    (editMembers, 85, 189 - 3),
    (btn_refresh_spots, 125, 189 - 3),
    (lbl_level_offset, 3, 212),
    (editLevelOffset, 85, 212 - 3),
    (btn_spot_manager, 125, 212 - 3),
    (lbl_xcontrol_title, x + 25, chatY + 6),
    (checkXControl, x - 2, chatY),
    (lbl_xcontrol_stop, x + 8, chatY + 25),
    (editXControlStop, x, chatY + 40),
    (lbl_xcontrol_delay1, x + 115, chatY + 25),
    (editXControlDelay1, x + 113, chatY + 40),
    (lbl_xcontrol_setpos, x + 205, chatY + 25),
    (editXControlSetPos, x + 176, chatY + 40),
    (lbl_xcontrol_setrange, x + 390, chatY + 25),
    (editXControlSetRange, x + 365, chatY + 40),
    (lbl_xcontrol_delay2, x + 558, chatY + 25),
    (editXControlDelay2, x + 555, chatY + 40),
    (lbl_xcontrol_start, x + 622, chatY + 25),
    (editXControlStart, x + 620, chatY + 40),
    (buttonSaveXControl, x + 722, chatY + 38),
]

# ============================================================
# Spot Manager Native GUI (Tab 1 Sub-View, 100% QtBind)
# ============================================================
HIDE_Y = -2000

# Top navigation
sm_btn_back = QtBind.createButton(tab1, 'sm_btn_back_clicked', ' < Back to Settings ', 0, HIDE_Y )
sm_lbl_title = QtBind.createLabel(tab1, '<b>Server Spots Moblist & Spot Manager</b>', 115, HIDE_Y + 5)
sm_lbl_db = QtBind.createLabel(tab1, 'DB:' + ('\u00A0' * 80), 370, HIDE_Y + 5)

# Left Column: Mob Filter & List (Width 265)
sm_lbl_search = QtBind.createLabel(tab1, 'Find:', 2, HIDE_Y + 28)
sm_edit_search = QtBind.createLineEdit(tab1, '', 30, HIDE_Y + 25, 60, 20)
sm_lbl_lv = QtBind.createLabel(tab1, 'Lv:', 94, HIDE_Y + 28)
sm_edit_min_lv = QtBind.createLineEdit(tab1, '1', 112, HIDE_Y + 25, 27, 20)
sm_lbl_dash = QtBind.createLabel(tab1, '-', 142, HIDE_Y + 28)
sm_edit_max_lv = QtBind.createLineEdit(tab1, '140', 149, HIDE_Y + 25, 27, 20)
sm_btn_filter = QtBind.createButton(tab1, 'sm_btn_filter_clicked', '   Filter   ', 182, HIDE_Y + 24)
sm_btn_reset = QtBind.createButton(tab1, 'sm_btn_reset_clicked', '                     Show all                     ', 2, HIDE_Y + 46)
sm_btn_unselect_all = QtBind.createButton(tab1, 'sm_btn_unselect_all_clicked', 'Unselect all', 182, HIDE_Y + 46)

sm_mob_list = QtBind.createList(tab1, 2, HIDE_Y + 68, 265, 230)
sm_lbl_mob_count = QtBind.createLabel(tab1, '99999 selected, 99999 shown (99999 total)     ', 2, HIDE_Y + 277)

# Middle Column: Add Settings & Action Buttons (Width ~124, x=270)
sm_lbl_add_opts = QtBind.createLabel(tab1, '<b>Add Settings:</b>', 270, HIDE_Y + 28)
sm_lbl_race = QtBind.createLabel(tab1, 'Race:', 270, HIDE_Y + 50)
sm_combo_race = QtBind.createCombobox(tab1, 308, HIDE_Y + 47, 82, 20)
QtBind.append(tab1, sm_combo_race, 'All')
QtBind.append(tab1, sm_combo_race, 'Chinese')
QtBind.append(tab1, sm_combo_race, 'Europe')

sm_lbl_range = QtBind.createLabel(tab1, 'Range:', 270, HIDE_Y + 73)
sm_edit_range = QtBind.createLineEdit(tab1, '75', 312, HIDE_Y + 70, 38, 20)

sm_btn_add_global = QtBind.createButton(tab1, 'sm_btn_add_global_clicked', ' Add to Global Spot > ', 269, HIDE_Y + 123)
sm_btn_rem_selected = QtBind.createButton(tab1, 'sm_btn_rem_selected_clicked', '    Remove Selected    ', 269, HIDE_Y + 146)
sm_btn_add_server = QtBind.createButton(tab1, 'sm_btn_add_server_clicked', ' Add to Server Spot > ', 269, HIDE_Y + 169)
sm_btn_view_map = QtBind.createButton(tab1, 'sm_btn_view_map_clicked', '🗺 Show on xSROMap', 269, HIDE_Y + 192)

sm_lbl_status = QtBind.createLabel(tab1, 'Ready' + ('\u00A0' * 80), 270, HIDE_Y + 222)

# Right Column: Global Spots & Server Based Spots (Width ~340, x=398)
sm_btn_all_global = QtBind.createButton(tab1, 'sm_btn_all_global_clicked', '[x] All', 642, HIDE_Y -2)
sm_global_list = QtBind.createList(tab1, 396, HIDE_Y + 22, 328, 135)


sm_btn_all_server = QtBind.createButton(tab1, 'sm_btn_all_server_clicked', '[x] All', 642, HIDE_Y + 290)
sm_server_list = QtBind.createList(tab1, 396, HIDE_Y + 157, 328, 135)

sm_lbl_spots_count = QtBind.createLabel(tab1, 'Global: 000 spots | Server: 000 spots' + ('\u00A0' * 100), 398, HIDE_Y + 277)

spot_mgr_widgets = [
    (sm_btn_back, 0, -2),
    (sm_lbl_title, 115, -3),
    (sm_lbl_db, 400, -3),
    (sm_lbl_search, 2, 28),
    (sm_edit_search, 30, 25),
    (sm_lbl_lv, 94, 28),
    (sm_edit_min_lv, 112, 25),
    (sm_lbl_dash, 142, 28),
    (sm_edit_max_lv, 149, 25),
    (sm_btn_filter, 182, 24),
    (sm_btn_reset, 0, 46),
    (sm_btn_unselect_all, 182, 46),
    (sm_mob_list, 0, 68),
    (sm_lbl_mob_count, 0, 298),
    (sm_lbl_add_opts, 270, 28),
    (sm_lbl_race, 270, 50),
    (sm_combo_race, 308, 47),
    (sm_lbl_range, 270, 73),
    (sm_edit_range, 312, 70),
    (sm_btn_add_global, 269, 123),
    (sm_btn_rem_selected, 269, 146),
    (sm_btn_add_server, 269, 169),
    (sm_btn_view_map, 269, 192),
    (sm_lbl_status, 270, 222),
    (sm_btn_all_global, 642, -2),
    (sm_global_list, 394, 22),
    (sm_btn_all_server, 642, 290),
    (sm_server_list, 394, 157),
    (sm_lbl_spots_count, 398, 298),
]

current_view = 'main'

def switch_view(view_name):
    global current_view
    if view_name == 'spot_manager':
        current_view = 'spot_manager'
        for w, orig_x, orig_y in main_view_widgets:
            QtBind.move(tab1, w, orig_x, orig_y - 2000)
        for w, orig_x, orig_y in spot_mgr_widgets:
            QtBind.move(tab1, w, orig_x, orig_y)
        if update_available:
            QtBind.move(tab1, btn_update_github, 564, -2000)

        # Default mob range: character level +- 5
        char_lv = None
        try:
            cdata = get_character_data()
            if cdata and 'level' in cdata and cdata['level']:
                char_lv = int(cdata['level'])
        except Exception:
            pass
        if char_lv and char_lv > 0:
            QtBind.setText(tab1, sm_edit_min_lv, str(max(1, char_lv - 5)))
            QtBind.setText(tab1, sm_edit_max_lv, str(char_lv + 5))

        sm_load_db_mobs()
        sm_refresh_spots()
        start_sm_click_timer()
    else:
        current_view = 'main'
        stop_sm_click_timer()
        for w, orig_x, orig_y in spot_mgr_widgets:
            QtBind.move(tab1, w, orig_x, orig_y - 2000)
        for w, orig_x, orig_y in main_view_widgets:
            if w == lbl_version:
                QtBind.move(tab1, w, lbl_version_x, orig_y)
            else:
                QtBind.move(tab1, w, orig_x, orig_y)
        if update_available:
            QtBind.move(tab1, btn_update_github, 564, 16)
        update_active_spots()
        refresh_spot_list()

# ============================================================
# Helper
# ============================================================
def get_character_name():
    try:
        data = get_character_data()
        if not data:
            return None
        if 'name' in data:
            return data['name']
    except:
        pass
    return None

def get_server_name():
    try:
        data = get_character_data() or {}
        for key in ('server', 'servername', 'server_name'):
            value = data.get(key)
            if value:
                return str(value).strip()
    except Exception:
        pass
    try:
        data = get_client() or {}
        for key in ('server', 'servername', 'server_name'):
            value = data.get(key)
            if value:
                return str(value).strip()
    except Exception:
        pass
    return 'UnknownServer'

def get_character_key(character=None, server=None):
    character = str(character or get_character_name() or '').strip()
    server = str(server or get_server_name() or 'UnknownServer').strip()
    if not character:
        return None
    return '%s_%s' % (server, character)

def _normalize_sro_path(p):
    if not p:
        return ''
    s = os.path.normpath(str(p)).replace('\\', '/').rstrip('/').lower()
    if s.endswith('.exe') or s.endswith('.bin'):
        last_slash = s.rfind('/')
        if last_slash != -1:
            s = s[:last_slash]
    return s

def _get_candidate_data_dirs():
    dirs = []
    try:
        plugin_dir = os.path.dirname(os.path.abspath(__file__))
        d1 = os.path.abspath(os.path.join(plugin_dir, '..', 'Data'))
        if os.path.exists(d1) and d1 not in dirs:
            dirs.append(d1)
    except Exception:
        pass
    try:
        cfg_dir = get_config_dir()
        if cfg_dir:
            d2 = os.path.abspath(os.path.join(cfg_dir, '..', 'Data'))
            if os.path.exists(d2) and d2 not in dirs:
                dirs.append(d2)
    except Exception:
        pass
    for d in [r'C:\SRO\BOT\phBot Testing\Data']:
        if os.path.exists(d) and d not in dirs:
            dirs.append(d)
    return dirs

def find_client_db3_path(client_path=None):
    global cached_db_path
    global client_db3_cache

    if not client_path:
        try:
            client = get_client() or {}
            client_path = client.get('path', '')
        except Exception:
            client_path = ''

    client_norm = _normalize_sro_path(client_path) if client_path else ''

    if client_norm and client_norm in client_db3_cache:
        cached = client_db3_cache[client_norm]
        if cached and os.path.exists(cached):
            cached_db_path = cached
            return cached

    data_dirs = _get_candidate_data_dirs()
    candidates = []
    for d in data_dirs:
        for f in glob.glob(os.path.join(d, '*.db3')):
            base_lower = os.path.basename(f).lower()
            if base_lower.startswith('login') or f in candidates:
                continue
            candidates.append(f)

    try:
        candidates.sort(key=os.path.getmtime, reverse=True)
    except Exception:
        pass

    if client_norm:
        for candidate in candidates:
            try:
                conn = sqlite3.connect(candidate)
                row = conn.execute("SELECT v FROM data WHERE k='path' LIMIT 1").fetchone()
                conn.close()
                if row and row[0]:
                    db_norm = _normalize_sro_path(row[0])
                    if (db_norm == client_norm or
                        client_norm.startswith(db_norm + '/') or
                        db_norm.startswith(client_norm + '/')):
                        client_db3_cache[client_norm] = candidate
                        cached_db_path = candidate
                        return candidate
            except Exception:
                pass

    if current_character and current_character in character_settings:
        last_db = character_settings[current_character].get('last_server_db')
        if last_db:
            for candidate in candidates:
                if os.path.basename(candidate).lower() == str(last_db).strip().lower():
                    cached_db_path = candidate
                    return candidate

    if len(candidates) == 1:
        return candidates[0]

    return None

def get_server_db_filename():
    db_path = find_client_db3_path()
    if db_path:
        return os.path.basename(db_path)
    if current_character and current_character in character_settings:
        last_db = character_settings[current_character].get('last_server_db')
        if last_db:
            return str(last_db).strip()
    return None

def get_active_spot_section():
    if spot_mode == 'server':
        db_file = get_server_db_filename()
        if db_file:
            return 'Spots_' + db_file
        server = get_server_name()
        if server and server != 'UnknownServer':
            return 'Spots_' + server + '.db3'
        return 'Spots_server.db3'
    return 'Spots'

def update_spot_mode_label():
    pass

def update_active_spots():
    global spots
    active_sec = get_active_spot_section()
    if active_sec not in spots_by_section:
        spots_by_section[active_sec] = []
    spots = spots_by_section[active_sec]
    spots.sort(key=lambda s: (s['level'], s['race']))
    refresh_spot_list()
    update_spot_mode_label()

def set_spot_mode(mode):
    global spot_mode
    mode = 'server' if str(mode).lower() == 'server' else 'global'
    spot_mode = mode
    QtBind.setChecked(tab1, checkGlobalSpots, spot_mode == 'global')
    QtBind.setChecked(tab1, checkServerSpots, spot_mode == 'server')
    update_active_spots()
    save_character_settings()
    save_config()
    log('%s: Switched to %s: [%s]' % (Plugin, 'Global Spots' if spot_mode == 'global' else 'Server based Spots', get_active_spot_section()))

def checkGlobalSpots_clicked(checked):
    if loading_character_settings:
        return
    if not checked and spot_mode == 'global':
        QtBind.setChecked(tab1, checkGlobalSpots, True)
        return
    set_spot_mode('global')

def checkServerSpots_clicked(checked):
    if loading_character_settings:
        return
    if not checked and spot_mode == 'server':
        QtBind.setChecked(tab1, checkServerSpots, True)
        return
    set_spot_mode('server')

# ============================================================
# Default Character Settings
# ============================================================
def get_default_character_settings():
    return {
        'enabled': False,
        'spot_mode': 'global',
        'last_server_db': '',
        'solo': False,
        'random_area': False,
        'dont_change_back_to_lower_spots': False,
        'members': 8,
        'levelOffset': 0,
        'xcontrol_enabled': False,
        'xcontrol_stop_command': 'STOP',
        'xcontrol_stop_delay_ms': 500,
        'xcontrol_setpos_command': 'SETPOS x% y% r% z%',
        'xcontrol_setrange_command': 'SETRADIUS %Range',
        'xcontrol_start_delay_ms': 500,
        'xcontrol_start_command': 'START',
        'hometown_enabled': False,
        'buy_items_enabled': False,
        'buy_gold_threshold': 0,
        'buy_keep_town_gold_enabled': False,
        'bought_items': [],
        'hometown_rules': _hometown_character_defaults() if 'hometown_rules' in globals() else [dict(r) for r in HOMETOWN_DEFAULTS]
    }

def finish_loading_character_settings():
    global loading_character_settings
    loading_character_settings = False
    if enabled and _bot_is_running():
        check_party()

# ============================================================
# Load & Save Character Settings
# ============================================================
def load_character_settings():
    global loading_character_settings
    global enabled
    global spot_mode
    global solo
    global random_area
    global dont_change_back_to_lower_spots
    global members
    global levelOffset
    global current_character
    global hometown_enabled
    global buy_items_enabled
    global BUY_GOLD_THRESHOLD
    global buy_keep_town_gold_enabled
    global xcontrol_enabled
    global xcontrol_stop_command
    global xcontrol_stop_delay_ms
    global xcontrol_setpos_command
    global xcontrol_setrange_command
    global xcontrol_start_delay_ms
    global xcontrol_start_command
    global auto_settings_signature

    character_name = get_character_name()
    if not character_name:
        return
    character = get_character_key(character_name)
    if not character:
        return

    legacy_name = character_name
    migrated_legacy_runtime = False
    if legacy_name in character_settings and legacy_name != character:
        legacy_settings = character_settings.pop(legacy_name)
        if character not in character_settings:
            character_settings[character] = legacy_settings
        elif isinstance(legacy_settings, dict):
            for key, value in legacy_settings.items():
                if key not in character_settings[character]:
                    character_settings[character][key] = value
        migrated_legacy_runtime = True

    char_file = get_character_config_path(character)
    if legacy_name != character:
        legacy_file = get_character_config_path(legacy_name)
        if legacy_file and os.path.exists(legacy_file) and not os.path.exists(char_file):
            try:
                os.replace(legacy_file, char_file)
            except Exception:
                pass

    if char_file and os.path.exists(char_file):
        _, loaded_set = _read_character_file(char_file)
        if loaded_set:
            character_settings[character] = loaded_set
    elif character not in character_settings:
        character_settings[character] = get_default_character_settings()

    current_character = character
    loading_character_settings = True

    settings = character_settings[character]
    enabled = settings['enabled']
    spot_mode_saved = settings.get('spot_mode', 'global')
    spot_mode = 'server' if str(spot_mode_saved).lower() == 'server' else 'global'
    QtBind.setChecked(tab1, checkGlobalSpots, spot_mode == 'global')
    QtBind.setChecked(tab1, checkServerSpots, spot_mode == 'server')

    hometown_enabled = bool(settings.get('hometown_enabled', True))
    buy_items_enabled = bool(settings.get('buy_items_enabled', False))
    buy_keep_town_gold_enabled = bool(settings.get('buy_keep_town_gold_enabled', False))

    try:
        BUY_GOLD_THRESHOLD = max(0, int(settings.get('buy_gold_threshold', 0)))
    except Exception:
        BUY_GOLD_THRESHOLD = 0

    solo = settings['solo']
    random_area = bool(settings.get('random_area', False))
    dont_change_back_to_lower_spots = bool(settings.get('dont_change_back_to_lower_spots', False))
    members = settings['members']
    levelOffset = settings['levelOffset']

    xcontrol_enabled = settings.get('xcontrol_enabled', False)
    xcontrol_stop_command = settings.get('xcontrol_stop_command', 'STOP')
    xcontrol_stop_delay_ms = clamp_delay(settings.get('xcontrol_stop_delay_ms', 500))
    xcontrol_setpos_command = settings.get('xcontrol_setpos_command', 'SETPOS x% y% r% z%')
    xcontrol_setrange_command = settings.get('xcontrol_setrange_command', 'SETRADIUS %Range')
    xcontrol_start_delay_ms = clamp_delay(settings.get('xcontrol_start_delay_ms', 500))
    xcontrol_start_command = settings.get('xcontrol_start_command', 'START')

    QtBind.setChecked(tab1, checkEnable, enabled)
    QtBind.setChecked(tab1, checkSolo, solo)
    QtBind.setChecked(tab1, checkRandomArea, random_area)
    QtBind.setChecked(tab1, checkNoDownlevel, dont_change_back_to_lower_spots)
    QtBind.setText(tab1, editMembers, str(members))
    QtBind.setText(tab1, editLevelOffset, str(levelOffset))
    QtBind.setChecked(tab1, checkXControl, xcontrol_enabled)

    if 'buy_items_check' in globals() and 'tab2' in globals():
        QtBind.setChecked(tab2, buy_items_check, buy_items_enabled)
    if 'buy_gold_threshold_edit' in globals() and 'tab2' in globals():
        QtBind.setText(tab2, buy_gold_threshold_edit, str(BUY_GOLD_THRESHOLD))
    if 'buy_keep_town_gold_check' in globals() and 'tab2' in globals():
        QtBind.setChecked(tab2, buy_keep_town_gold_check, buy_keep_town_gold_enabled)

    load_xcontrol_tab1()
    if 'tab2' in globals():
        _hometown_refresh_tab2()

    update_active_spots()

    auto_settings_signature = None
    Timer(1.0, finish_loading_character_settings, []).start()
    if migrated_legacy_runtime:
        save_config()
    log('%s: Settings for [%s] loaded' % (Plugin, character))

def save_character_settings():
    global current_character
    global buy_items_enabled
    global BUY_GOLD_THRESHOLD
    global buy_keep_town_gold_enabled

    if not current_character:
        current_character = get_character_key()
    if not current_character:
        return

    settings = character_settings.get(
        current_character,
        get_default_character_settings()
    )

    settings['enabled'] = enabled
    settings['spot_mode'] = spot_mode
    db_file = get_server_db_filename()
    if db_file:
        settings['last_server_db'] = db_file
    settings['solo'] = solo
    settings['random_area'] = bool(random_area)
    settings['dont_change_back_to_lower_spots'] = bool(dont_change_back_to_lower_spots)
    settings['members'] = members
    settings['levelOffset'] = levelOffset
    settings['buy_items_enabled'] = bool(buy_items_enabled)
    settings['buy_keep_town_gold_enabled'] = bool(buy_keep_town_gold_enabled)

    try:
        BUY_GOLD_THRESHOLD = max(0, int(BUY_GOLD_THRESHOLD))
    except Exception:
        BUY_GOLD_THRESHOLD = 0
    settings['buy_gold_threshold'] = BUY_GOLD_THRESHOLD

    settings['xcontrol_enabled'] = xcontrol_enabled
    settings['xcontrol_stop_command'] = xcontrol_stop_command
    settings['xcontrol_stop_delay_ms'] = xcontrol_stop_delay_ms
    settings['xcontrol_setpos_command'] = xcontrol_setpos_command
    settings['xcontrol_setrange_command'] = xcontrol_setrange_command
    settings['xcontrol_start_delay_ms'] = xcontrol_start_delay_ms
    settings['xcontrol_start_command'] = xcontrol_start_command

    character_settings[current_character] = settings

# ============================================================
# Action Buttons Logic
# ============================================================
def btn_walk_clicked():
    global last_assigned_spot_level
    index = QtBind.currentIndex(tab1, spotList)
    if index < 0 or index >= len(spots):
        log('%s: Please select a spot from the list first!' % Plugin)
        return

    spot = spots[index]
    last_assigned_spot_level = spot.get('level')
    log('%s: Generating path to [%s]...' % (Plugin, spot['name']))

    stop_script()
    stop_bot()
    stop_trace()
    stop_trade()

    try:
        lines = generate_script(spot['r'], spot['x'], spot['y'], spot['z'])
        if lines:
            script_str = '\n'.join([str(line).strip() for line in lines if str(line).strip()])
            start_script(script_str)
            log('%s: Walking to spot...' % Plugin)
        else:
            log('%s: Could not generate path! Maybe already there or unreachable.' % Plugin)
    except Exception as ex:
        log('%s: Walk error: %s' % (Plugin, ex))

def btn_stop_clicked():
    stop_script()
    stop_bot()
    stop_trace()
    stop_trade()
    log('%s: All actions stopped by user.' % Plugin)

def btn_refresh_spots_clicked():
    try:
        _reload_spots_from_disk()
        total_spots_count = sum(len(s) for s in spots_by_section.values())
        log('%s: Spots successfully refreshed from file. Total spots: %d' % (Plugin, total_spots_count))
    except Exception as ex:
        log('%s: Error refreshing spots: %s' % (Plugin, ex))

def btn_spot_manager_clicked():
    switch_view('spot_manager')

def sm_btn_back_clicked():
    switch_view('main')

def open_spot_in_map(x, y, z, region, name=''):
    try:
        r = int(region)
        # SRO 16-bit region: Caves/Dungeons have bit 15 set (32768..65535).
        # In phBot / signed short, they appear as negative numbers (e.g. -30000, -32767).
        # xSROMap expects unsigned region (0..65535).
        r_unsigned = (r & 0xFFFF) if r < 0 else r
        x_sec = r_unsigned & 0xFF
        y_sec = (r_unsigned >> 8) & 0xFF

        fx, fy, fz = float(x), float(y), float(z)

        # URL format: ?x=X&y=Y&z=Z&region=Region
        if r_unsigned < 32768:
            # World Map:
            # Sector base is 135 in X, 92 in Y
            base_x = (x_sec - 135) * 192.0
            base_y = (y_sec - 92) * 192.0
            url_x = int(round((fx - base_x) * 10.0))
            url_y = int(round((fy - base_y) * 10.0))
            url_z = int(round(fz * 10.0))
        else:
            # Cave / Dungeon (region >= 32768):
            # Official JellyBitz xSROMap synchronization formula for phBot:
            # phBot_posX = ((region & 0xFF) - 128) * 192 + x / 10
            # phBot_posY = ((region >> 8) - 128) * 192 + y / 10
            # Reverse:
            base_x = (x_sec - 128) * 192.0
            base_y = (y_sec - 128) * 192.0
            url_x = int(round((fx - base_x) * 10.0))
            url_y = int(round((fy - base_y) * 10.0))
            url_z = int(round(fz))

        url = 'https://jellybitz.github.io/xSROMap/?x=%d&y=%d&z=%d&region=%d' % (
            url_x, url_y, url_z, r_unsigned
        )
        log('%s: Open JellyBitz xSROMap %s' % (Plugin, url))
        webbrowser.open_new_tab(url)
    except Exception as ex:
        log('%s: Error opening map: %s' % (Plugin, ex))

def btn_view_map_clicked():
    idx = QtBind.currentIndex(tab1, spotList)
    if 0 <= idx < len(spots):
        s = spots[idx]
        open_spot_in_map(s.get('x', 0), s.get('y', 0), s.get('z', 0), s.get('r', 0), s.get('name', 'Spot'))
        return

    pos = get_position()
    if pos:
        open_spot_in_map(pos['x'], pos['y'], pos['z'], pos['region'], 'Current Position')
    else:
        log('%s: Please select a spot from the list first!' % Plugin)

# ============================================================
# Tab 1 Callbacks
# ============================================================
def checkEnable_clicked(checked):
    global enabled
    if loading_character_settings:
        return
    enabled = bool(checked)
    save_character_settings()
    save_config()
    if enabled:
        log('%s: Plugin enabled for [%s]' % (Plugin, current_character))
        if _bot_is_running():
            check_party()
    else:
        log('%s: Plugin disabled for [%s]' % (Plugin, current_character))

def checkSolo_clicked(checked):
    global solo
    if loading_character_settings:
        return
    solo = bool(checked)
    save_character_settings()
    save_config()
    if solo:
        log('%s: Solo mode enabled for [%s]' % (Plugin, current_character))
    else:
        log('%s: Party mode enabled for [%s]' % (Plugin, current_character))
    if enabled and _bot_is_running():
        check_party()

def checkRandomArea_clicked(checked):
    global random_area
    if loading_character_settings:
        return
    random_area = bool(checked)
    save_character_settings()
    save_config()
    if random_area:
        log('%s: Take random trainingsarea on change enabled for [%s]' % (Plugin, current_character))
    else:
        log('%s: Take random trainingsarea on change disabled for [%s]' % (Plugin, current_character))

def checkNoDownlevel_clicked(checked):
    global dont_change_back_to_lower_spots
    if loading_character_settings:
        return
    dont_change_back_to_lower_spots = bool(checked)
    save_character_settings()
    save_config()
    if dont_change_back_to_lower_spots:
        log('%s: Prevent changing to lower spots on downlevel enabled for [%s]' % (Plugin, current_character))
    else:
        log('%s: Prevent changing to lower spots on downlevel disabled for [%s]' % (Plugin, current_character))

# ============================================================
# Chat Control Settings
# ============================================================
def clamp_delay(value):
    try:
        value = int(value)
    except:
        return 500
    return max(0, min(60000, value))

def load_xcontrol_tab1():
    QtBind.setText(tab1, editXControlStop, xcontrol_stop_command)
    QtBind.setText(tab1, editXControlDelay1, str(xcontrol_stop_delay_ms))
    QtBind.setText(tab1, editXControlSetPos, xcontrol_setpos_command)
    QtBind.setText(tab1, editXControlSetRange, xcontrol_setrange_command)
    QtBind.setText(tab1, editXControlDelay2, str(xcontrol_start_delay_ms))
    QtBind.setText(tab1, editXControlStart, xcontrol_start_command)

def read_xcontrol_tab1():
    global xcontrol_stop_command
    global xcontrol_stop_delay_ms
    global xcontrol_setpos_command
    global xcontrol_setrange_command
    global xcontrol_start_delay_ms
    global xcontrol_start_command

    xcontrol_stop_command = QtBind.text(tab1, editXControlStop).strip()
    xcontrol_stop_delay_ms = clamp_delay(QtBind.text(tab1, editXControlDelay1))
    xcontrol_setpos_command = QtBind.text(tab1, editXControlSetPos).strip()
    xcontrol_setrange_command = QtBind.text(tab1, editXControlSetRange).strip()
    xcontrol_start_delay_ms = clamp_delay(QtBind.text(tab1, editXControlDelay2))
    xcontrol_start_command = QtBind.text(tab1, editXControlStart).strip()

def saveXControl_clicked():
    if not current_character:
        log('%s: No active character. Chat settings were not saved.' % Plugin)
        return
    read_xcontrol_tab1()
    save_character_settings()
    save_config()
    log('%s: Chat Control settings saved for [%s].' % (Plugin, current_character))

def checkXControl_clicked(checked):
    global xcontrol_enabled
    if loading_character_settings:
        return
    xcontrol_enabled = bool(checked)
    read_xcontrol_tab1()
    save_character_settings()
    save_config()
    log('%s: Spot change %s for [%s].' % (Plugin, 'enabled' if checked else 'disabled', current_character))

def send_xcontrol_party(message):
    if not xcontrol_enabled:
        return False
    if not message:
        return True
    try:
        msg_str = str(message).strip()
        if not msg_str:
            return True
        result = phBotChat.Party(msg_str)
        if result:
            log('%s: Party command sent: [%s]' % (Plugin, msg_str))
            return True
        log('%s: Failed to send Party command: [%s] (Not in party or chat blocked)' % (Plugin, msg_str))
    except Exception as ex:
        log('%s: Chat error: %s' % (Plugin, ex))
    return False

def format_xcontrol_command(template, spot):
    if not spot:
        return template or ''
    try:
        r_val = str(spot.get('r', ''))
        x_val = str(spot.get('x', ''))
        y_val = str(spot.get('y', ''))
        z_val = str(spot.get('z', ''))
        rad_val = str(spot.get('radius', ''))
        values = {
            'x': x_val,
            'X': x_val,
            'y': y_val,
            'Y': y_val,
            'r': r_val,
            'R': r_val,
            'z': z_val,
            'Z': z_val,
            'region': r_val,
            'radius': rad_val,
            'range': rad_val,
            'Range': rad_val,
            'spot': str(spot.get('name', '')),
            'level': str(spot.get('level', '')),
            'race': str(spot.get('race', '')),
            'char': str(get_character_name() or '')
        }
        command = str(template or '')
        replacements = [
            ('%Range%', values['Range']),
            ('%Range', values['Range']),
            ('%X%', values['x']),
            ('%Y%', values['y']),
            ('%R%', values['r']),
            ('%Z%', values['z']),
            ('x%', values['x']),
            ('y%', values['y']),
            ('r%', values['r']),
            ('z%', values['z']),
            ('{x}', values['x']),
            ('{y}', values['y']),
            ('{r}', values['r']),
            ('{z}', values['z']),
            ('{region}', values['region']),
            ('{radius}', values['radius']),
            ('{range}', values['range']),
            ('{Range}', values['Range']),
            ('{spot}', values['spot']),
            ('{level}', values['level']),
            ('{race}', values['race']),
            ('{char}', values['char'])
        ]
        for placeholder, value in replacements:
            command = command.replace(placeholder, value)
        return command
    except Exception as ex:
        log('%s: Error formatting xControl command: %s' % (Plugin, ex))
        return template or ''

def send_xcontrol_stop(spot=None):
    if xcontrol_enabled:
        send_xcontrol_party(format_xcontrol_command(xcontrol_stop_command, spot))

def send_xcontrol_setpos(spot):
    if xcontrol_enabled and spot:
        send_xcontrol_party(format_xcontrol_command(xcontrol_setpos_command, spot))

def send_xcontrol_setrange(spot):
    if xcontrol_enabled and spot:
        send_xcontrol_party(format_xcontrol_command(xcontrol_setrange_command, spot))

def send_xcontrol_start(spot=None):
    if xcontrol_enabled:
        send_xcontrol_party(format_xcontrol_command(xcontrol_start_command, spot))

# ============================================================
# Spot Management
# ============================================================
def clamp_number(value, minimum, maximum):
    try:
        value = int(value)
    except:
        return None
    return max(minimum, min(maximum, value))

def useMonsterName_clicked(checked):
    global use_monstername_as_name
    use_monstername_as_name = bool(checked)
    save_spots_file()

def useMobLevel_clicked(checked):
    global use_mob_level
    use_mob_level = bool(checked)
    save_spots_file()

def _resolve_monster_info(monster, db_conn=None):
    if not isinstance(monster, dict):
        return None, None
    name = str(monster.get('name') or '').strip()
    servername = str(monster.get('servername') or '').strip()
    model_id = monster.get('model')
    level = monster.get('level')

    if model_id is not None:
        try:
            m_data = get_monster(int(model_id))
            if isinstance(m_data, dict):
                if not name:
                    name = str(m_data.get('name') or '').strip()
                if not servername:
                    servername = str(m_data.get('servername') or '').strip()
                if level is None:
                    level = m_data.get('level')
        except Exception:
            pass

    if (not name or level is None) and servername:
        try:
            m_data = get_monster_string(servername)
            if isinstance(m_data, dict):
                if not name:
                    name = str(m_data.get('name') or '').strip()
                if level is None:
                    level = m_data.get('level')
        except Exception:
            pass

    if (not name or level is None) and db_conn is not None:
        try:
            row = None
            if model_id is not None:
                row = db_conn.execute('SELECT name, servername, level FROM monsters WHERE id=? LIMIT 1', (int(model_id),)).fetchone()
            if not row and servername:
                row = db_conn.execute('SELECT name, servername, level FROM monsters WHERE servername=? LIMIT 1', (servername,)).fetchone()
            if row:
                if not name and row[0]:
                    name = str(row[0]).strip()
                if not servername and row[1]:
                    servername = str(row[1]).strip()
                if level is None and row[2] is not None:
                    level = int(row[2])
        except Exception:
            pass

    if not name and servername:
        name = servername

    try:
        level = int(level) if level is not None else None
        if level is not None and (level < 1 or level > 255):
            level = None
    except (TypeError, ValueError):
        level = None
    return (name or None), level

def get_most_common_monster_name():
    try:
        monsters = get_monsters()
    except Exception as ex:
        log('%s: get_monsters() error: %s' % (Plugin, ex))
        return None
    if not monsters:
        log('%s: get_monsters() returned 0 nearby monsters (stand next to live mobs).' % Plugin)
        return None
    values = monsters.values() if isinstance(monsters, dict) else monsters
    db_path = _buy_items_db_path((get_client() or {}).get('path', ''))
    db_conn = sqlite3.connect(db_path) if db_path and os.path.exists(db_path) else None
    counts = {}
    try:
        for monster in values:
            name, _ = _resolve_monster_info(monster, db_conn)
            if name:
                counts[name] = counts.get(name, 0) + 1
    finally:
        if db_conn:
            db_conn.close()
    if not counts:
        return None
    return max(counts, key=counts.get)

def get_most_common_monster_level():
    try:
        monsters = get_monsters()
    except Exception as ex:
        log('%s: get_monsters() error: %s' % (Plugin, ex))
        return None
    if not monsters:
        log('%s: get_monsters() returned 0 nearby monsters (stand next to live mobs).' % Plugin)
        return None
    values = monsters.values() if isinstance(monsters, dict) else monsters
    db_path = _buy_items_db_path((get_client() or {}).get('path', ''))
    db_conn = sqlite3.connect(db_path) if db_path and os.path.exists(db_path) else None
    records = []
    key_counts = {}
    try:
        for monster in values:
            if not isinstance(monster, dict):
                continue
            name, mob_level = _resolve_monster_info(monster, db_conn)
            if mob_level is None:
                continue
            group_key = name or str(monster.get('model') or monster.get('servername') or mob_level)
            records.append((group_key, mob_level))
            key_counts[group_key] = key_counts.get(group_key, 0) + 1
    finally:
        if db_conn:
            db_conn.close()
    if not records or not key_counts:
        return None
    most_common_key = max(key_counts, key=key_counts.get)
    level_counts = {}
    for group_key, mob_level in records:
        if group_key == most_common_key:
            level_counts[mob_level] = level_counts.get(mob_level, 0) + 1
    if not level_counts:
        return None
    return max(level_counts, key=level_counts.get)

def addSpot_clicked():
    race = QtBind.text(tab1, comboRace)
    if race not in ['Europe', 'Chinese', 'All']:
        log('%s: Invalid race!' % Plugin)
        return

    if bool(QtBind.isChecked(tab1, checkMobLevel)):
        mob_level = get_most_common_monster_level()
        if mob_level is None:
            log('%s: Use Mob Lvl is enabled, but no valid nearby monster levels were found.' % Plugin)
            return
        level = mob_level
        QtBind.setText(tab1, editLevel, str(level))
    else:
        level = clamp_number(QtBind.text(tab1, editLevel), 1, 255)
        if level is None:
            log('%s: Invalid level!' % Plugin)
            return

    if bool(QtBind.isChecked(tab1, checkMonsterName)):
        name = get_most_common_monster_name()
        if not name:
            log('%s: Use monstername as name is enabled, but no nearby monster names were found.' % Plugin)
            return
        QtBind.setText(tab1, editName, name)
    else:
        name = QtBind.text(tab1, editName).strip()
        if not name:
            log('%s: Please enter a spot name!' % Plugin)
            return

    radius = clamp_number(QtBind.text(tab1, editRange), 0, 255)
    if radius is None:
        log('%s: Invalid range!' % Plugin)
        return

    try:
        position = get_position()
        if not position:
            log('%s: Could not get current position!' % Plugin)
            return
        region = int(position['region'])
        pos_x = int(position['x'])
        pos_y = int(position['y'])
        pos_z = int(position['z'])
    except Exception as ex:
        log('%s: Error reading position: %s' % (Plugin, ex))
        return

    spot = {
        'race': race,
        'level': level,
        'name': name,
        'r': region,
        'x': pos_x,
        'y': pos_y,
        'z': pos_z,
        'radius': radius
    }
    active_sec = get_active_spot_section()
    sec_spots = spots_by_section.setdefault(active_sec, [])
    sec_spots.append(spot)
    sec_spots.sort(key=lambda s: (s['level'], s['race']))
    update_active_spots()
    save_spots_file()
    log('%s: Added spot [%s] to [%s] Race=%s Level=%d Region=%d X=%d Y=%d Z=%d Range=%d' %
        (Plugin, name, active_sec, race, level, region, pos_x, pos_y, pos_z, radius))
    QtBind.setText(tab1, editName, '')
    QtBind.setText(tab1, editLevel, '1')
    QtBind.setText(tab1, editRange, '75')

def deleteSpot_clicked():
    active_sec = get_active_spot_section()
    sec_spots = spots_by_section.setdefault(active_sec, [])
    index = QtBind.currentIndex(tab1, spotList)
    if index < 0 or index >= len(sec_spots):
        log('%s: Please select a spot first!' % Plugin)
        return
    deleted_spot = sec_spots.pop(index)
    update_active_spots()
    save_spots_file()
    log('%s: Deleting spot [%s] from [%s]' % (Plugin, deleted_spot['name'], active_sec))

def refresh_spot_list():
    QtBind.clear(tab1, spotList)
    if not spots:
        return
    nbsp = '\u00a0'
    fig_space = '\u2007'
    max_id_len = max(2, len(str(len(spots))))
    max_lvl_len = max(2, max((len(str(s.get('level', 1))) for s in spots), default=2))
    max_rng_len = max(2, max((len(str(s.get('radius', 50))) for s in spots), default=2))

    for index, spot in enumerate(spots, start=1):
        idx_str = str(index).rjust(max_id_len, '0')
        lvl_str = str(spot.get('level', 1)).rjust(max_lvl_len, fig_space)
        r_str = str(spot.get('r', 0)).rjust(6, fig_space)
        x_str = str(spot.get('x', 0)).rjust(6, fig_space)
        y_str = str(spot.get('y', 0)).rjust(6, fig_space)
        z_str = str(spot.get('z', 0)).rjust(6, fig_space)
        rng_str = str(spot.get('radius', 50)).rjust(max_rng_len, fig_space)
        race_str = str(spot.get('race', 'All')).ljust(7)
        name_str = str(spot.get('name', 'Unnamed'))

        raw_line = '[%s]  Lv.%s  [%s,%s,%s,%s]  Range %s  %s  %s' % (
            idx_str,
            lvl_str,
            r_str,
            x_str,
            y_str,
            z_str,
            rng_str,
            race_str,
            name_str
        )
        text = raw_line.replace(' ', nbsp)
        QtBind.append(tab1, spotList, text)

# ============================================================
# Training Area & Party Handling
# ============================================================
def get_character_race():
    try:
        data = get_character_data()
        return 'Europe' if data.get('model', 0) > 10000 else 'Chinese'
    except Exception as ex:
        log('%s: Race detection error: %s' % (Plugin, ex))
        return None

def get_available_spots():
    race = get_character_race()
    if not race:
        return []
    race_lower = race.lower()
    available = []
    for spot in spots:
        s_race = str(spot.get('race', 'All')).strip().lower()
        if s_race == 'all' or s_race == race_lower:
            available.append(spot)
    return available

def is_character_alive():
    try:
        data = get_character_data()
    except:
        return False
    if not data:
        return False
    return not data.get('dead', False)

def cancel_area_change_timer():
    global area_change_timer
    if area_change_timer is not None:
        try:
            area_change_timer.cancel()
        except:
            pass
    area_change_timer = None

def reset_area_change_death_timer():
    global area_change_death_remaining
    area_change_death_remaining = None

def schedule_area_change(delay_seconds):
    global area_change_timer
    cancel_area_change_timer()
    area_change_timer = Timer(max(0.05, delay_seconds), continue_area_change, [])
    area_change_timer.start()

def return_to_town_after_death_timeout():
    global area_change_pending
    global area_change_stage
    global area_change_death_remaining

    cancel_area_change_timer()
    area_change_pending = True
    area_change_stage = 4
    area_change_death_remaining = None

    log(
        '%s: Character stayed dead for %d seconds. Returning to town. '
        'Local bot will start again after %d ms.'
        % (Plugin, DEATH_WAIT_TIMEOUT, int(RETURN_TO_TOWN_START_DELAY * 1000))
    )

    try:
        stop_bot()
    except:
        pass
    try:
        inject_joymax(0x3053, b'\x01', False)
    except Exception as ex:
        log('%s: Error returning character to town: %s' % (Plugin, ex))

    Timer(RETURN_TO_TOWN_START_DELAY, finish_forced_return, []).start()

def start_chat_area_change(area):
    global area_change_stage
    global area_change_pending
    global pending_area

    if not xcontrol_enabled:
        area_change_pending = False
        pending_area = None
        area_change_stage = 0
        reset_area_change_death_timer()
        return
    area_change_stage = 3
    send_xcontrol_stop(area)
    schedule_area_change(xcontrol_stop_delay_ms / 1000.0)

def continue_chat_area_change():
    global area_change_pending
    global pending_area
    global area_change_stage
    global area_change_timer

    area_change_timer = None
    if not area_change_pending or not pending_area:
        return
    area = pending_area
    if area_change_stage == 3:
        send_xcontrol_setpos(area)
        time.sleep(0.2)
        send_xcontrol_setrange(area)
        area_change_stage = 5
        schedule_area_change(xcontrol_start_delay_ms / 1000.0)
        return
    if area_change_stage == 5:
        send_xcontrol_start(area)
        log('%s: Local bot + Chat area change sequence completed for [%s].' % (Plugin, area['name']))
        area_change_pending = False
        pending_area = None
        area_change_stage = 0
        reset_area_change_death_timer()
        return

def finish_forced_return():
    global area_change_stage
    global area_change_pending
    global pending_area

    try:
        if _bot_is_running():
            started = True
        else:
            started = start_bot()
        if not started and not _bot_is_running():
            log('%s: Local bot did not start after forced return; retrying in 3 seconds.' % Plugin)
            Timer(3.0, finish_forced_return, []).start()
            return
        log('%s: Local bot started after forced return to town.' % Plugin)
    except Exception as ex:
        log('%s: Error starting local bot after forced return: %s. Retrying in 3 seconds.' % (Plugin, ex))
        Timer(3.0, finish_forced_return, []).start()
        return

    if enabled and xcontrol_enabled and area_change_pending and pending_area:
        start_chat_area_change(pending_area)
    else:
        area_change_pending = False
        pending_area = None
        area_change_stage = 0
        reset_area_change_death_timer()

def check_level(level):
    global area_change_pending
    global last_assigned_spot_level

    if globals().get('buy_items_state') is not None or globals().get('hometown_state') is not None:
        return

    if area_change_pending:
        return

    available_spots = get_available_spots()
    if not available_spots:
        log('%s: No valid training spots for this character!' % Plugin)
        return

    effective_level = max(1, min(255, level + levelOffset))
    eligible_spots = [spot for spot in available_spots if spot['level'] <= effective_level]
    currentArea = get_training_area() or {}

    if eligible_spots:
        highest_level = max(spot['level'] for spot in eligible_spots)
        candidate_spots = [spot for spot in eligible_spots if spot['level'] == highest_level]

        if random_area and len(candidate_spots) > 1:
            current_candidate = None
            for s in candidate_spots:
                try:
                    if (
                        int(currentArea.get('region', -1)) == int(s.get('r', -2))
                        and abs(float(currentArea.get('x', 0)) - float(s.get('x', 0))) < 3.0
                        and abs(float(currentArea.get('y', 0)) - float(s.get('y', 0))) < 3.0
                    ):
                        current_candidate = s
                        break
                except Exception:
                    continue

            if current_candidate is not None:
                newArea = current_candidate
            else:
                newArea = random.choice(candidate_spots)
        else:
            newArea = candidate_spots[0]
    else:
        lowest_level = min(spot['level'] for spot in available_spots)
        lowest_spots = [spot for spot in available_spots if spot['level'] == lowest_level]

        if random_area and len(lowest_spots) > 1:
            current_lowest = None
            for s in lowest_spots:
                try:
                    if (
                        int(currentArea.get('region', -1)) == int(s.get('r', -2))
                        and abs(float(currentArea.get('x', 0)) - float(s.get('x', 0))) < 3.0
                        and abs(float(currentArea.get('y', 0)) - float(s.get('y', 0))) < 3.0
                    ):
                        current_lowest = s
                        break
                except Exception:
                    continue

            if current_lowest is not None:
                newArea = current_lowest
            else:
                newArea = random.choice(lowest_spots)
        else:
            newArea = lowest_spots[0]

    if (
        (currentArea.get('x') == newArea['x']
         and currentArea.get('y') == newArea['y']
         and currentArea.get('z') == newArea['z']
         and currentArea.get('region') == newArea['r'])
        or (
            int(currentArea.get('region', -1)) == int(newArea.get('r', -2))
            and abs(float(currentArea.get('x', 0)) - float(newArea.get('x', 0))) < 3.0
            and abs(float(currentArea.get('y', 0)) - float(newArea.get('y', 0))) < 3.0
        )
    ):
        return

    if dont_change_back_to_lower_spots:
        current_spot = None
        for s in available_spots:
            try:
                if (
                    int(currentArea.get('region', -1)) == int(s.get('r', -2))
                    and abs(float(currentArea.get('x', 0)) - float(s.get('x', 0))) < 3.0
                    and abs(float(currentArea.get('y', 0)) - float(s.get('y', 0))) < 3.0
                ):
                    current_spot = s
                    break
            except Exception:
                continue

        if current_spot is None:
            for sec_spots in spots_by_section.values():
                for s in sec_spots:
                    try:
                        if (
                            int(currentArea.get('region', -1)) == int(s.get('r', -2))
                            and abs(float(currentArea.get('x', 0)) - float(s.get('x', 0))) < 3.0
                            and abs(float(currentArea.get('y', 0)) - float(s.get('y', 0))) < 3.0
                        ):
                            current_spot = s
                            break
                    except Exception:
                        continue
                if current_spot is not None:
                    break

        current_spot_level = None
        current_spot_name = 'Current Spot'
        if current_spot is not None:
            current_spot_level = current_spot.get('level')
            current_spot_name = current_spot.get('name', 'Current Spot')
            last_assigned_spot_level = current_spot_level
        elif last_assigned_spot_level is not None:
            current_spot_level = last_assigned_spot_level
            current_spot_name = 'Last Spot'

        if current_spot_level is not None and newArea['level'] < current_spot_level:
            log('%s: Downlevel detected (Level %d). Keeping [%s] (Spot Level %d) instead of changing back to lower spot [%s] (Spot Level %d).' %
                (Plugin, level, current_spot_name, current_spot_level, newArea['name'], newArea['level']))
            return

    last_assigned_spot_level = newArea.get('level')
    log('%s: Changing training area to [%s] Spot Level %d' % (Plugin, newArea['name'], newArea['level']))
    start_area_change(newArea)

def start_area_change(newArea):
    global area_change_pending
    global pending_area
    global area_change_stage
    global area_change_death_remaining
    global last_assigned_spot_level
    global area_change_start_time

    area_change_pending = True
    area_change_start_time = time.time()
    pending_area = newArea
    last_assigned_spot_level = newArea.get('level')
    area_change_stage = 1
    area_change_death_remaining = None

    stop_bot()
    set_training_script('')
    schedule_area_change(xcontrol_stop_delay_ms / 1000.0)

def continue_area_change():
    global area_change_pending
    global pending_area
    global area_change_timer
    global area_change_stage
    global area_change_death_remaining

    area_change_timer = None
    if not area_change_pending or not pending_area:
        return
    if not enabled:
        area_change_pending = False
        pending_area = None
        area_change_stage = 0
        reset_area_change_death_timer()
        return

    if area_change_stage == 4:
        finish_forced_return()
        return

    if area_change_stage in (1, 2) and not is_character_alive():
        if area_change_death_remaining is None:
            area_change_death_remaining = DEATH_WAIT_TIMEOUT
            log('%s: Character died during area change. Waiting up to %d seconds for resurrection.' % (Plugin, DEATH_WAIT_TIMEOUT))
        area_change_death_remaining -= 1
        if area_change_death_remaining <= 0:
            return_to_town_after_death_timeout()
            return
        schedule_area_change(1.0)
        return

    area_change_death_remaining = None
    area = pending_area

    if area_change_stage == 1:
        try:
            set_training_position(area['r'], area['x'], area['y'], area['z'])
            set_training_radius(area['radius'])
        except Exception as ex:
            log('%s: Error applying training area: %s' % (Plugin, ex))
            schedule_area_change(1.0)
            return
        area_change_stage = 2
        schedule_area_change(xcontrol_start_delay_ms / 1000.0)
        return

    if area_change_stage == 2:
        try:
            start_bot()
        except Exception as ex:
            log('%s: Error starting local bot after area change: %s' % (Plugin, ex))
            schedule_area_change(1.0)
            return
        log('%s: Local bot started at training area [%s].' % (Plugin, str(area.get('name', 'Unknown'))))
        if xcontrol_enabled:
            start_chat_area_change(area)
        else:
            area_change_pending = False
            pending_area = None
            area_change_stage = 0
            reset_area_change_death_timer()
        return

    if area_change_stage in (3, 5):
        continue_chat_area_change()
        return

    area_change_pending = False
    pending_area = None
    area_change_stage = 0
    reset_area_change_death_timer()

def check_party():
    character = get_character_data()
    if not character or 'level' not in character:
        return
    level = character['level']
    if solo:
        check_level(level)
        return
    party = get_party()
    if not party or len(party) != members:
        return
    lowestLvl = level
    for key in party:
        try:
            member = party[key]
            if member['name'] == character['name']:
                continue
            memberLevel = member.get('level', 0)
            if 0 < memberLevel < lowestLvl:
                lowestLvl = memberLevel
        except:
            continue
    check_level(lowestLvl)

# ============================================================
# Save & Load Configuration File
# ============================================================
def _read_character_file(file_path):
    if not file_path or not os.path.exists(file_path):
        return None, None
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        section = ''
        char_name = None
        c_set = get_default_character_settings()
        rules = _hometown_copy_defaults()
        has_rules = False

        for raw_line in lines:
            line = raw_line.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('[') and line.endswith(']'):
                section = line[1:-1].strip()
                if section not in ('Settings', 'Spots', 'XControl') and not section.startswith('Spots_'):
                    char_name = section
                continue

            if '=' in line:
                k, v = line.split('=', 1)
                k = k.strip()
                v = v.strip()
                if k == 'enabled': c_set['enabled'] = (v == '1')
                elif k == 'spot_mode': c_set['spot_mode'] = v.lower()
                elif k == 'last_server_db': c_set['last_server_db'] = v
                elif k == 'hometown_enabled': c_set['hometown_enabled'] = (v == '1')
                elif k == 'buy_items_enabled': c_set['buy_items_enabled'] = (v == '1')
                elif k == 'buy_keep_town_gold_enabled': c_set['buy_keep_town_gold_enabled'] = (v == '1')
                elif k == 'buy_gold_threshold':
                    try: c_set['buy_gold_threshold'] = max(0, int(v))
                    except Exception: c_set['buy_gold_threshold'] = 0
                elif k == 'bought_items':
                    c_set['bought_items'] = [item.strip() for item in v.split(',') if item.strip()]
                elif k == 'solo': c_set['solo'] = (v == '1')
                elif k == 'random_area': c_set['random_area'] = (v == '1')
                elif k == 'dont_change_back_to_lower_spots': c_set['dont_change_back_to_lower_spots'] = (v == '1')
                elif k == 'members':
                    try: c_set['members'] = max(1, min(8, int(v)))
                    except Exception: c_set['members'] = 8
                elif k == 'levelOffset':
                    try: c_set['levelOffset'] = max(-255, min(255, int(v)))
                    except Exception: c_set['levelOffset'] = 0
                elif k == 'xcontrol_enabled': c_set['xcontrol_enabled'] = (v == '1')
                elif k == 'xcontrol_stop': c_set['xcontrol_stop_command'] = v
                elif k == 'xcontrol_stopDelayMs': c_set['xcontrol_stop_delay_ms'] = clamp_delay(v)
                elif k == 'xcontrol_setpos': c_set['xcontrol_setpos_command'] = v
                elif k == 'xcontrol_setrange': c_set['xcontrol_setrange_command'] = v
                elif k == 'xcontrol_startDelayMs': c_set['xcontrol_start_delay_ms'] = clamp_delay(v)
                elif k == 'xcontrol_start': c_set['xcontrol_start_command'] = v
            elif '|' in line:
                parts = line.split('|')
                if len(parts) >= 4:
                    try:
                        idx = int(parts[0])
                        if 0 <= idx < len(HOMETOWN_DEFAULTS):
                            rules[idx]['enabled'] = (parts[1] == '1')
                            rules[idx]['race'] = parts[2] if parts[2] in _hometown_race_options() else HOMETOWN_DEFAULTS[idx]['race']
                            rules[idx]['level'] = max(0, min(255, int(parts[3])))
                            if len(parts) >= 5 and rules[idx].get('custom_town') and parts[4] in _hometown_town_options():
                                rules[idx]['town'] = parts[4]
                                town_base = next((r for r in HOMETOWN_DEFAULTS if not r.get('custom_town') and r['town'] == parts[4]), HOMETOWN_DEFAULTS[0])
                                rules[idx]['teleport'] = tuple(town_base['teleport'])
                                rules[idx]['spawn'] = tuple(town_base['spawn'])
                            has_rules = True
                    except Exception:
                        pass

        if has_rules:
            c_set['hometown_rules'] = rules

        if not char_name:
            char_name = os.path.splitext(os.path.basename(file_path))[0]

        return char_name, c_set
    except Exception as ex:
        log('%s: Error reading character file [%s]: %s' % (Plugin, file_path, ex))
        return None, None

def _read_spots_file():
    global spots_by_section
    global use_monstername_as_name
    global use_mob_level

    if not os.path.exists(SPOTS_FILE):
        return

    try:
        with open(SPOTS_FILE, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        new_spots_by_sec = {'Spots': []}
        section = ''

        for raw_line in lines:
            line = raw_line.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('[') and line.endswith(']'):
                section = line[1:-1].strip()
                if section == 'Spots' or section.startswith('Spots_'):
                    new_spots_by_sec.setdefault(section, [])
                continue

            if section == 'Settings' and '=' in line:
                k, v = line.split('=', 1)
                k = k.strip()
                v = v.strip()
                if k == 'use_monstername_as_name':
                    use_monstername_as_name = (v == '1')
                    if 'checkMonsterName' in globals() and 'tab1' in globals():
                        QtBind.setChecked(tab1, checkMonsterName, use_monstername_as_name)
                elif k == 'use_mob_level':
                    use_mob_level = (v == '1')
                    if 'checkMobLevel' in globals() and 'tab1' in globals():
                        QtBind.setChecked(tab1, checkMobLevel, use_mob_level)
                continue

            if section == 'Spots' or section.startswith('Spots_'):
                parts = line.split('|')
                if len(parts) == 8:
                    try:
                        race = parts[0]
                        if race in ['Europe', 'Chinese', 'All']:
                            level = max(1, min(255, int(parts[1])))
                            name = parts[2] if parts[2] else 'Unnamed'
                            spot_item = {
                                'race': race,
                                'level': level,
                                'name': name,
                                'r': int(parts[3]),
                                'x': int(parts[4]),
                                'y': int(parts[5]),
                                'z': int(parts[6]),
                                'radius': max(0, min(255, int(parts[7])))
                            }
                            new_spots_by_sec.setdefault(section, []).append(spot_item)
                    except Exception:
                        pass

        for s_list in new_spots_by_sec.values():
            s_list.sort(key=lambda s: (s['level'], s['race']))

        spots_by_section = new_spots_by_sec
        update_active_spots()
    except Exception as ex:
        log('%s: Error reading spots file: %s' % (Plugin, ex))

def _buy_items_max_allowed(servername):
    return 2 if '_RING_' in str(servername or '').upper() else 1

def save_character_file(character=None):
    if not character:
        character = current_character
    if not character:
        return
    file_path = get_character_config_path(character)
    if not file_path:
        return

    settings = character_settings.get(character)
    if not isinstance(settings, dict):
        settings = get_default_character_settings()
        character_settings[character] = settings

    try:
        if not os.path.exists(CONFIG_DIR):
            os.makedirs(CONFIG_DIR)

        temp_file = '%s.%d.tmp' % (file_path, os.getpid())
        for attempt in range(10):
            try:
                with open(temp_file, 'w', encoding='utf-8') as f:
                    f.write('[%s]\n' % character)
                    f.write('enabled=%d\n' % (1 if settings.get('enabled') else 0))
                    f.write('spot_mode=%s\n' % str(settings.get('spot_mode', 'global')))
                    if settings.get('last_server_db'):
                        f.write('last_server_db=%s\n' % str(settings['last_server_db']))
                    f.write('hometown_enabled=%d\n' % (1 if settings.get('hometown_enabled', True) else 0))
                    f.write('buy_items_enabled=%d\n' % (1 if settings.get('buy_items_enabled', False) else 0))
                    f.write('buy_keep_town_gold_enabled=%d\n' % (1 if settings.get('buy_keep_town_gold_enabled', False) else 0))
                    try:
                        threshold = max(0, int(settings.get('buy_gold_threshold', 0)))
                    except Exception:
                        threshold = 0
                    f.write('buy_gold_threshold=%d\n' % threshold)
                    bought_names = []
                    for item_name in settings.get('bought_items', []):
                        item_name = str(item_name or '').strip()
                        if item_name and not item_name.isdigit():
                            name_u = item_name.upper()
                            max_allowed = _buy_items_max_allowed(name_u)
                            current_count = sum(1 for v in bought_names if v.strip().upper() == name_u)
                            if current_count < max_allowed:
                                bought_names.append(item_name)
                    settings['bought_items'] = bought_names
                    f.write('bought_items=%s\n' % ','.join(bought_names))
                    f.write('solo=%d\n' % (1 if settings.get('solo') else 0))
                    f.write('random_area=%d\n' % (1 if settings.get('random_area') else 0))
                    f.write('dont_change_back_to_lower_spots=%d\n' % (1 if settings.get('dont_change_back_to_lower_spots') else 0))
                    f.write('members=%d\n' % settings.get('members', 8))
                    f.write('levelOffset=%d\n' % settings.get('levelOffset', 0))
                    f.write('xcontrol_enabled=%d\n' % (1 if settings.get('xcontrol_enabled', False) else 0))
                    f.write('xcontrol_stop=%s\n' % str(settings.get('xcontrol_stop_command', 'STOP')).replace('\n', ' '))
                    f.write('xcontrol_stopDelayMs=%d\n' % clamp_delay(settings.get('xcontrol_stop_delay_ms', 500)))
                    f.write('xcontrol_setpos=%s\n' % str(settings.get('xcontrol_setpos_command', 'SETPOS x% y% r% z%')).replace('\n', ' '))
                    f.write('xcontrol_setrange=%s\n' % str(settings.get('xcontrol_setrange_command', 'SETRADIUS %Range')).replace('\n', ' '))
                    f.write('xcontrol_startDelayMs=%d\n' % clamp_delay(settings.get('xcontrol_start_delay_ms', 500)))
                    f.write('xcontrol_start=%s\n' % str(settings.get('xcontrol_start_command', 'START')).replace('\n', ' '))

                    rules = settings.get('hometown_rules')
                    if not isinstance(rules, list) or len(rules) != len(HOMETOWN_DEFAULTS):
                        rules = _hometown_character_defaults()['hometown_rules']
                        settings['hometown_rules'] = rules
                    for idx, rule in enumerate(rules):
                        if not isinstance(rule, dict):
                            rule = HOMETOWN_DEFAULTS[idx]
                        enabled_value = 1 if bool(rule.get('enabled', False)) else 0
                        race_value = str(rule.get('race', HOMETOWN_DEFAULTS[idx]['race']))
                        if race_value not in ('Chinese', 'Europe', 'All'):
                            race_value = HOMETOWN_DEFAULTS[idx]['race']
                        level_value = max(0, min(255, int(rule.get('level', HOMETOWN_DEFAULTS[idx]['level']))))
                        town_value = str(rule.get('town', HOMETOWN_DEFAULTS[idx]['town'])).replace('|', ' ')
                        f.write('%d|%d|%s|%d|%s\n' % (idx, enabled_value, race_value, level_value, town_value))

                os.replace(temp_file, file_path)
                break
            except (IOError, OSError):
                time.sleep(0.02 + random.uniform(0.01, 0.05))
        else:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception:
                pass
    except Exception as ex:
        log('%s: Error saving character configuration [%s]: %s' % (Plugin, character, ex))

def save_spots_file():
    try:
        if not os.path.exists(CONFIG_DIR):
            os.makedirs(CONFIG_DIR)

        temp_file = '%s.%d.tmp' % (SPOTS_FILE, os.getpid())
        for attempt in range(10):
            try:
                with open(temp_file, 'w', encoding='utf-8') as f:
                    f.write('[Settings]\n')
                    f.write('use_monstername_as_name=%d\n' % (1 if use_monstername_as_name else 0))
                    f.write('use_mob_level=%d\n' % (1 if use_mob_level else 0))
                    f.write('\n')

                    # Write [Spots]
                    f.write('[Spots]\n')
                    global_spots = spots_by_section.get('Spots', [])
                    global_spots.sort(key=lambda s: (s['level'], s['race']))
                    for spot in global_spots:
                        safe_name = str(spot.get('name', 'Unnamed')).replace('|', '/')
                        f.write('%s|%d|%s|%d|%d|%d|%d|%d\n' %
                            (spot['race'], spot['level'], safe_name, spot['r'], spot['x'], spot['y'], spot['z'], spot['radius']))
                    f.write('\n')

                    # Write all [Spots_*]
                    for sec_name in sorted(spots_by_section.keys()):
                        if sec_name == 'Spots' or not sec_name.startswith('Spots_'):
                            continue
                        f.write('[%s]\n' % sec_name)
                        sec_spots = spots_by_section[sec_name]
                        sec_spots.sort(key=lambda s: (s['level'], s['race']))
                        for spot in sec_spots:
                            safe_name = str(spot.get('name', 'Unnamed')).replace('|', '/')
                            f.write('%s|%d|%s|%d|%d|%d|%d|%d\n' %
                                (spot['race'], spot['level'], safe_name, spot['r'], spot['x'], spot['y'], spot['z'], spot['radius']))
                        f.write('\n')

                os.replace(temp_file, SPOTS_FILE)
                break
            except (IOError, OSError):
                time.sleep(0.02 + random.uniform(0.01, 0.05))
        else:
            try:
                if os.path.exists(temp_file):
                    os.remove(temp_file)
            except Exception:
                pass
    except Exception as ex:
        log('%s: Error saving spots file: %s' % (Plugin, ex))

def save_config(save_spots=False):
    try:
        if current_character:
            read_xcontrol_tab1()
            save_character_settings()
            save_character_file(current_character)
        if save_spots:
            save_spots_file()
    except Exception as ex:
        log('%s: Error saving configuration: %s' % (Plugin, ex))

def _migrate_legacy_config():
    global spots_by_section
    global use_monstername_as_name
    global use_mob_level
    if not os.path.exists(CONFIG_DIR):
        try:
            os.makedirs(CONFIG_DIR)
        except Exception:
            pass

    if not os.path.exists(OLD_CONFIG_FILE):
        try:
            plugin_dir = os.path.dirname(OLD_CONFIG_FILE)
            for f in os.listdir(plugin_dir):
                if f.startswith(os.path.basename(OLD_CONFIG_FILE) + '.migrating'):
                    full_p = os.path.join(plugin_dir, f)
                    if time.time() - os.path.getmtime(full_p) > 60:
                        try: os.remove(full_p)
                        except Exception: pass
        except Exception:
            pass
        return

    my_migrating_file = OLD_CONFIG_FILE + ('.migrating.%d' % os.getpid())
    try:
        os.replace(OLD_CONFIG_FILE, my_migrating_file)
    except Exception:
        time.sleep(0.3)
        return

    try:
        log('%s: Found legacy config %s. Migrating to %s/ ...' %
            (Plugin, os.path.basename(OLD_CONFIG_FILE), os.path.basename(CONFIG_DIR)))

        with open(my_migrating_file, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        migrated_settings = {}
        migrated_chars = {}
        migrated_hometown = {}
        migrated_spots = {'Spots': []}

        section = ''
        character = None

        for raw_line in lines:
            line = raw_line.strip()
            if not line or line.startswith('#'):
                continue
            if line.startswith('[') and line.endswith(']'):
                section = line[1:-1].strip()
                if section == 'Spots' or section.startswith('Spots_'):
                    character = None
                    migrated_spots.setdefault(section, [])
                elif section.startswith('Character:'):
                    character = section[len('Character:'):].strip()
                    if character not in migrated_chars:
                        migrated_chars[character] = get_default_character_settings()
                elif section not in ('Settings', 'XControl') and not section.startswith('Hometown:'):
                    character = section
                    if character not in migrated_chars:
                        migrated_chars[character] = get_default_character_settings()
                else:
                    character = None
                continue

            if section == 'Settings' and '=' in line:
                k, v = line.split('=', 1)
                k = k.strip()
                v = v.strip()
                migrated_settings[k] = v
                continue

            if section == 'Spots' or section.startswith('Spots_'):
                parts = line.split('|')
                if len(parts) == 8:
                    try:
                        race = parts[0]
                        if race in ['Europe', 'Chinese', 'All']:
                            level = max(1, min(255, int(parts[1])))
                            name = parts[2] if parts[2] else 'Unnamed'
                            spot_item = {
                                'race': race,
                                'level': level,
                                'name': name,
                                'r': int(parts[3]),
                                'x': int(parts[4]),
                                'y': int(parts[5]),
                                'z': int(parts[6]),
                                'radius': max(0, min(255, int(parts[7])))
                            }
                            migrated_spots.setdefault(section, []).append(spot_item)
                    except Exception:
                        pass
                continue

            if character and character in migrated_chars:
                c_set = migrated_chars[character]
                if '=' in line:
                    k, v = line.split('=', 1)
                    k = k.strip()
                    v = v.strip()
                    if k == 'enabled': c_set['enabled'] = (v == '1')
                    elif k == 'spot_mode': c_set['spot_mode'] = v.lower()
                    elif k == 'last_server_db': c_set['last_server_db'] = v
                    elif k == 'hometown_enabled': c_set['hometown_enabled'] = (v == '1')
                    elif k == 'buy_items_enabled': c_set['buy_items_enabled'] = (v == '1')
                    elif k == 'buy_keep_town_gold_enabled': c_set['buy_keep_town_gold_enabled'] = (v == '1')
                    elif k == 'buy_gold_threshold':
                        try: c_set['buy_gold_threshold'] = max(0, int(v))
                        except Exception: c_set['buy_gold_threshold'] = 0
                    elif k == 'bought_items':
                        c_set['bought_items'] = [item.strip() for item in v.split(',') if item.strip()]
                    elif k == 'solo': c_set['solo'] = (v == '1')
                    elif k == 'random_area': c_set['random_area'] = (v == '1')
                    elif k == 'dont_change_back_to_lower_spots': c_set['dont_change_back_to_lower_spots'] = (v == '1')
                    elif k == 'members':
                        try: c_set['members'] = max(1, min(8, int(v)))
                        except Exception: c_set['members'] = 8
                    elif k == 'levelOffset':
                        try: c_set['levelOffset'] = max(-255, min(255, int(v)))
                        except Exception: c_set['levelOffset'] = 0
                    elif k == 'xcontrol_enabled': c_set['xcontrol_enabled'] = (v == '1')
                    elif k == 'xcontrol_stop': c_set['xcontrol_stop_command'] = v
                    elif k == 'xcontrol_stopDelayMs': c_set['xcontrol_stop_delay_ms'] = clamp_delay(v)
                    elif k == 'xcontrol_setpos': c_set['xcontrol_setpos_command'] = v
                    elif k == 'xcontrol_setrange': c_set['xcontrol_setrange_command'] = v
                    elif k == 'xcontrol_startDelayMs': c_set['xcontrol_start_delay_ms'] = clamp_delay(v)
                    elif k == 'xcontrol_start': c_set['xcontrol_start_command'] = v
                elif '|' in line:
                    parts = line.split('|')
                    if len(parts) >= 4:
                        rules = migrated_hometown.setdefault(character, _hometown_copy_defaults())
                        try:
                            idx = int(parts[0])
                            if 0 <= idx < len(HOMETOWN_DEFAULTS):
                                rules[idx]['enabled'] = (parts[1] == '1')
                                rules[idx]['race'] = parts[2] if parts[2] in _hometown_race_options() else HOMETOWN_DEFAULTS[idx]['race']
                                rules[idx]['level'] = max(0, min(255, int(parts[3])))
                                if len(parts) >= 5 and rules[idx].get('custom_town') and parts[4] in _hometown_town_options():
                                    rules[idx]['town'] = parts[4]
                                    town_base = next((r for r in HOMETOWN_DEFAULTS if not r.get('custom_town') and r['town'] == parts[4]), HOMETOWN_DEFAULTS[0])
                                    rules[idx]['teleport'] = tuple(town_base['teleport'])
                                    rules[idx]['spawn'] = tuple(town_base['spawn'])
                        except Exception:
                            pass

        for c_name, r_list in migrated_hometown.items():
            if c_name in migrated_chars:
                migrated_chars[c_name]['hometown_rules'] = r_list

        if os.path.exists(SPOTS_FILE):
            try:
                _read_spots_file()
                for sec, s_list in migrated_spots.items():
                    target_list = spots_by_section.setdefault(sec, [])
                    for sp in s_list:
                        if not any(s['r'] == sp['r'] and s['x'] == sp['x'] and s['y'] == sp['y'] and s['level'] == sp['level'] for s in target_list):
                            target_list.append(sp)
                save_spots_file()
            except Exception:
                pass
        else:
            if 'use_monstername_as_name' in migrated_settings:
                use_monstername_as_name = (migrated_settings['use_monstername_as_name'] == '1')
            if 'use_mob_level' in migrated_settings:
                use_mob_level = (migrated_settings['use_mob_level'] == '1')
            spots_by_section = migrated_spots
            save_spots_file()

        for c_name, c_data in migrated_chars.items():
            character_settings[c_name] = c_data
            save_character_file(c_name)

        try:
            os.remove(my_migrating_file)
        except Exception:
            pass

        log('%s: Migration complete! Saved %d character files and %d spot sections in %s/' %
            (Plugin, len(migrated_chars), len(migrated_spots), os.path.basename(CONFIG_DIR)))
    except Exception as ex:
        log('%s: Error during legacy config migration: %s' % (Plugin, ex))

def load_config():
    global spots
    global spots_by_section
    global character_settings
    global use_monstername_as_name
    global use_mob_level

    spots = []
    spots_by_section = {'Spots': []}
    character_settings = {}
    use_monstername_as_name = False
    use_mob_level = False
    if 'checkMonsterName' in globals() and 'tab1' in globals():
        QtBind.setChecked(tab1, checkMonsterName, False)
    if 'checkMobLevel' in globals() and 'tab1' in globals():
        QtBind.setChecked(tab1, checkMobLevel, False)

    if not os.path.exists(CONFIG_DIR):
        try:
            os.makedirs(CONFIG_DIR)
        except Exception:
            pass

    _migrate_legacy_config()

    if os.path.exists(SPOTS_FILE):
        _read_spots_file()
    else:
        save_spots_file()
        update_active_spots()

    try:
        if os.path.exists(CONFIG_DIR):
            for fname in os.listdir(CONFIG_DIR):
                if fname.lower().endswith('.txt') and fname.lower() != 'spots.txt':
                    fpath = os.path.join(CONFIG_DIR, fname)
                    c_name, c_set = _read_character_file(fpath)
                    if c_name and c_set:
                        character_settings[c_name] = c_set
    except Exception as ex:
        log('%s: Error reading character configs: %s' % (Plugin, ex))

    total_spots_count = sum(len(s) for s in spots_by_section.values())
    log('%s: Loaded %d spots across %d sections and %d character settings.' %
        (Plugin, total_spots_count, len(spots_by_section), len(character_settings)))
    refresh_spot_list()

# ============================================================
# Auto Hometown & Auto Buy GUI (Tab 2)
# ============================================================
tab2 = QtBind.init(__name__, Plugin + '(+)')

buy_items_pending = False

buy_items_check = QtBind.createCheckBox(tab2, 'buy_items_clicked', '', 0, 0)
QtBind.createLabel(tab2, '<b>Enable Buy Newly Available NPC Items</b>', 25, 5)

buy_keep_town_gold_check = QtBind.createCheckBox(tab2, 'buy_keep_town_gold_clicked', '', 0, 20)
QtBind.createLabel(tab2, 'Keep enough Gold for Town Loop Items', 25, 25)
btn_clear_bought_log = QtBind.createButton(tab2, 'btn_clear_bought_log_clicked', 'Clear bought item log', 260, 18)

QtBind.createLabel(tab2, '*Must have at least 2 "Return Scrolls" set in (Town > Buy)', 5, 73)
QtBind.createLabel(tab2, '*Must enable "Equip better items" in (Training Area > Options)', 5, 90)

QtBind.createLabel(tab2, 'Dont buy items if that will result in Gold beeing lower then:', 5, 45)
buy_gold_threshold_edit = QtBind.createLineEdit(tab2, '0', 290, 43, 90, 20)

# ============================================================
# SP Gap Calculator GUI
# ============================================================
calc_y = 145

QtBind.createLabel(tab2, '<b>SP Gap Calculator</b>', 5, calc_y)

calc_live_btn = QtBind.createButton(tab2, 'calc_get_live_stats_clicked', 'Get Live Stats', 208, calc_y + 80)

QtBind.createLabel(tab2, 'Current Skill Points:', 5, calc_y + 25)
calc_cur_sp_edit = QtBind.createLineEdit(tab2, '0', 134, calc_y + 22, 70, 20)

QtBind.createLabel(tab2, 'Current Percent:', 5, calc_y + 45)
calc_cur_perc_edit = QtBind.createLineEdit(tab2, '0.00', 134, calc_y + 42, 70, 20)

QtBind.createLabel(tab2, 'Current Level:', 5, calc_y + 65)
calc_start_lvl_edit = QtBind.createLineEdit(tab2, '1', 134, calc_y + 62, 70, 20)

QtBind.createLabel(tab2, 'Current Mastery Level:', 5, calc_y + 85)
calc_mastery_lvl_edit = QtBind.createLineEdit(tab2, '1', 134, calc_y + 82, 70, 20)

QtBind.createLabel(tab2, 'Wanted Full Farmed Level:', 5, calc_y + 105)
calc_max_lvl_edit = QtBind.createLineEdit(tab2, '110', 134, calc_y + 102, 70, 20)

calc_btn = QtBind.createButton(tab2, 'calc_sp_clicked', 'Calculate SP and Gap', 208, calc_y + 102)

calc_result_label1 = QtBind.createLabel(tab2, 'Skills and Mastery will be taken from the Mastery Tab                                        ', 5, calc_y + 135)
calc_result_label2 = QtBind.createLabel(tab2, 'Results will be displayed here.                                                              ', 5, calc_y + 150)

buy_items_state = None

BUY_REGION_TOWN = {
    25000: 'Jangan', 26265: 'Donwhang', 23687: 'Hotan', 27244: 'Samarkand',
    26959: 'Constantinople', 23088: 'Alexandria (South)', 23089: 'Alexandria (South)',
    23602: 'Alexandria (North)', 23603: 'Alexandria (North)'
}

def buy_keep_town_gold_clicked(checked):
    global buy_keep_town_gold_enabled
    if globals().get('loading_character_settings', False):
        return
    buy_keep_town_gold_enabled = bool(checked)
    if current_character:
        save_config()
    log('%s: Keep Gold for Town Loop Items %s.' % (Plugin, 'enabled' if buy_keep_town_gold_enabled else 'disabled'))

def buy_items_clicked(checked):
    global buy_items_enabled
    if globals().get('loading_character_settings', False):
        return
    buy_items_enabled = bool(checked)
    if current_character:
        save_config()
    log('%s: Buy Newly Available NPC Items %s.' % (Plugin, 'enabled' if buy_items_enabled else 'disabled'))

def btn_clear_bought_log_clicked():
    char_key = get_character_key()
    cleared_count = 0
    if char_key and char_key in character_settings:
        items = character_settings[char_key].get('bought_items', [])
        cleared_count = len(items)
        character_settings[char_key]['bought_items'] = []
    elif current_character and current_character in character_settings:
        items = character_settings[current_character].get('bought_items', [])
        cleared_count = len(items)
        character_settings[current_character]['bought_items'] = []

    save_character_settings()
    save_config()
    char_display = char_key or current_character or 'Current Character'
    log('%s: Cleared bought item log (%d item(s) removed) for [%s].' % (Plugin, cleared_count, char_display))

# ============================================================
# SP Gap Calculator Logic & Live Stats
# ============================================================
BASE_EXP_TABLE = {
    1: 118, 2: 470, 3: 1058, 4: 1880, 5: 2938,
    6: 5640, 7: 9048, 8: 13160, 9: 17978, 10: 23500,
    11: 34898, 12: 47940, 13: 62628, 14: 78960, 15: 96938,
    16: 127840, 17: 161798, 18: 198810, 19: 238878, 20: 282000,
    21: 351231, 22: 427755, 23: 512196, 24: 605232, 25: 707587,
    26: 820046, 27: 943453, 28: 1078717, 29: 1226815, 30: 1388803,
    31: 1595229, 32: 1818827, 33: 2060796, 34: 2322414, 35: 2605043,
    36: 2910129, 37: 3239210, 38: 3593924, 39: 3976012, 40: 4387323,
    41: 4869381, 42: 5382982, 43: 5929882, 44: 6511920, 45: 7131034,
    46: 7789258, 47: 8488730, 48: 9231697, 49: 10020519, 50: 10857676,
    51: 11857343, 52: 12913686, 53: 14029449, 54: 15207495, 55: 16450818,
    56: 17762545, 57: 19145941, 58: 20604414, 59: 22141527, 60: 23760997,
    61: 25933410, 62: 28214785, 63: 30609702, 64: 39747505, 65: 51493509,
    66: 55474876, 67: 59648780, 68: 64023195, 69: 68606389, 70: 73406955,
    71: 79345238, 72: 85573753, 73: 92104572, 74: 98950215, 75: 106123703,
    76: 113638552, 77: 121508783, 78: 129748946, 79: 138374168, 80: 147400127,
    81: 158227752, 82: 169572387, 83: 181455292, 84: 193898546, 85: 206925087,
    86: 220558723, 87: 234824141, 88: 249746989, 89: 265353867, 90: 281672373,
    91: 369337595, 92: 473538898, 93: 430636533, 94: 688586209, 95: 686078166,
    96: 630281734, 97: 843249355, 98: 963955058, 99: 1322659532, 100: 1406035568,
    101: 1507651756, 102: 1614099432, 103: 1725577160, 104: 1842290785, 105: 1964454143,
    106: 2232028247, 107: 2639178042, 108: 3090465239, 109: 3588823339, 110: 4044607839,
    111: 6342300802, 112: 7495254648, 113: 8779389668, 114: 10203570829, 115: 12192800339,
    116: 13948011363, 117: 15870878638, 118: 17972080107, 119: 20262851391, 120: 22755008066,
    121: 24551657674, 122: 26614561510, 123: 28779142660, 124: 31049644611, 125: 33430476547,
    126: 35926212174, 127: 38541604951, 128: 41281587057, 129: 44151282294, 130: 47156004475,
    131: 50301275119, 132: 54073768581, 133: 58027339335, 134: 62169457897, 135: 66507876793,
    136: 71050649083, 137: 78593877695, 138: 86525755868, 139: 94862812879, 140: 103622218294,
}

def calc_get_live_stats_clicked():
    try:
        char_data = get_character_data()
        if not char_data:
            QtBind.setText(tab2, calc_result_label1, 'Error: Character not logged in or data unavailable.               ')
            QtBind.setText(tab2, calc_result_label2, '')
            return

        lvl = int(char_data.get('level', 1) or 1)
        QtBind.setText(tab2, calc_start_lvl_edit, str(lvl))

        sp = int(char_data.get('sp', 0) or 0)
        QtBind.setText(tab2, calc_cur_sp_edit, str(sp))

        # Berechne die exakten Prozente direkt aus den phBot-Daten (ohne DB-Abfrage!)
        perc = 0.0
        cur_exp = float(char_data.get('current_exp', char_data.get('exp', 0)) or 0)
        max_exp = float(char_data.get('max_exp', 0) or 0)
        
        if max_exp > 0:
            perc = (100.0 / max_exp) * cur_exp
            perc = max(0.0, min(perc, 99.99))
        else:
            # Fallback
            perc = float(char_data.get('percent', char_data.get('exp_percent', 0.0)) or 0.0)

        QtBind.setText(tab2, calc_cur_perc_edit, f"{perc:.2f}")

        masteries = get_mastery() or {}
        max_mastery = 1
        if masteries:
            levels = [int(m.get('level', 0)) for m in masteries.values() if m]
            if levels:
                max_mastery = max(levels)
        QtBind.setText(tab2, calc_mastery_lvl_edit, str(max_mastery))

        QtBind.setText(tab2, calc_result_label1, 'Live stats successfully loaded from client!                          ')
        QtBind.setText(tab2, calc_result_label2, f'Loaded: Lvl {lvl}, SP {sp}, Perc {perc:.2f}%, Mastery {max_mastery}')
        log('%s: SP Calculator loaded live stats for [%s].' % (Plugin, get_character_name() or 'Unknown'))
    except Exception as ex:
        QtBind.setText(tab2, calc_result_label1, 'Error reading live stats. Check logs.                                 ')
        QtBind.setText(tab2, calc_result_label2, '')
        log('%s: Error in calc_get_live_stats_clicked: %s' % (Plugin, ex))

def calc_sp_clicked():
    try:
        cur_sp = int(QtBind.text(tab2, calc_cur_sp_edit))
        cur_perc_str = QtBind.text(tab2, calc_cur_perc_edit).replace(',', '.')
        cur_perc = float(cur_perc_str)
        cur_perc = max(0.0, min(cur_perc, 99.99))

        start_lvl = int(QtBind.text(tab2, calc_start_lvl_edit))
        start_mastery_lvl = int(QtBind.text(tab2, calc_mastery_lvl_edit))
        max_lvl = int(QtBind.text(tab2, calc_max_lvl_edit))
    except:
        QtBind.setText(tab2, calc_result_label1, 'Error: Please enter valid numbers.                                ')
        QtBind.setText(tab2, calc_result_label2, '')
        return

    char_name = get_character_name()
    server_name = get_server_name()
    if not char_name:
        QtBind.setText(tab2, calc_result_label1, 'Error: Character is not logged in.                              ')
        QtBind.setText(tab2, calc_result_label2, '')
        return

    profile_path = os.path.join(get_config_dir(), f"{server_name}_{char_name}.json")
    if not os.path.exists(profile_path):
        QtBind.setText(tab2, calc_result_label1, f'Error: Profile {server_name}_{char_name}.json missing.          ')
        QtBind.setText(tab2, calc_result_label2, '')
        return

    try:
        with open(profile_path, 'r', encoding='utf-8') as f:
            profile_data = json.load(f)
    except:
        QtBind.setText(tab2, calc_result_label1, 'Error: Failed to read JSON profile.                             ')
        QtBind.setText(tab2, calc_result_label2, '')
        return

    masteries = profile_data.get('Auto Mastery', {}).get('Mastery', [])
    skills = [s.strip() for s in profile_data.get('Auto Mastery', {}).get('Skill', [])]
    mastery_count = len(masteries)

    client = get_client()
    db_path = _buy_items_db_path(client.get('path', ''))
    if not db_path:
        QtBind.setText(tab2, calc_result_label1, 'Error: data.db3 not found.                                      ')
        QtBind.setText(tab2, calc_result_label2, '')
        return

    sp_needed = 0
    server_exp_by_lvl = {}
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        if skills:
            placeholders = ','.join('?' for _ in skills)
            query = f"SELECT SUM(sp) as total_sp FROM skills WHERE sp BETWEEN 0 AND 999999 AND mastery > 0 AND level BETWEEN ? AND ? AND name IN ({placeholders})"
            params = [start_mastery_lvl + 1, max_lvl] + skills
            row = conn.execute(query, params).fetchone()
            if row and row['total_sp']:
                sp_needed += row['total_sp']

        query = "SELECT SUM(sp) as total_sp FROM leveldata WHERE level BETWEEN ? AND ?"
        row = conn.execute(query, (start_mastery_lvl + 1, max_lvl)).fetchone()
        if row and row['total_sp']:
            sp_needed += (row['total_sp'] * mastery_count)

        try:
            for r in conn.execute("SELECT level, player FROM leveldata WHERE level BETWEEN 1 AND 140"):
                l_val = int(r['level'])
                p_val = int(r['player'] or 0)
                if p_val > 0:
                    server_exp_by_lvl[l_val] = p_val
        except Exception:
            pass
    finally:
        conn.close()

    sp_needed -= cur_sp
    if sp_needed < 0:
        sp_needed = 0

    SP_GAP_TABLE = {
        1: [1,2,0,0,0,0,0,0,0,0], 2: [3,3,4,0,0,0,0,0,0,0], 3: [4,5,6,7,0,0,0,0,0,0],
        4: [5,6,8,9,12,0,0,0,0,0], 5: [6,8,9,12,15,19,0,0,0,0], 6: [10,12,15,19,24,30,40,0,0,0],
        7: [14,17,21,26,32,41,55,78,0,0], 8: [17,21,26,32,41,52,70,99,157,0],
        9: [21,26,32,39,49,63,84,119,190,400], 10: [25,30,37,46,58,75,99,141,224,472],
        11: [34,41,51,63,79,101,135,191,304,642], 12: [43,52,64,80,100,128,171,243,385,813],
        13: [52,63,78,96,121,156,208,294,467,986], 14: [61,74,91,113,142,183,244,345,549,1158],
        15: [70,85,105,130,163,210,279,396,629,1328], 16: [86,105,129,160,201,259,345,489,776,1638],
        17: [102,125,153,190,239,307,409,579,920,1943], 18: [118,144,177,219,275,354,472,668,1061,2240],
        19: [133,163,200,247,310,399,532,754,1198,2528], 20: [148,181,222,274,345,443,591,837,1330,2807],
        21: [173,212,260,322,404,520,693,982,1559,3292], 22: [199,243,298,369,464,597,796,1127,1790,3779],
        23: [225,275,337,417,524,674,899,1273,2022,4269], 24: [251,306,376,466,585,752,1003,1421,2256,4763],
        25: [277,339,415,514,646,831,1108,1570,2493,5263], 26: [304,371,455,564,708,911,1215,1721,2733,5769],
        27: [331,404,496,614,772,992,1323,1874,2976,6283], 28: [358,438,537,665,836,1075,1433,2030,3224,6807],
        29: [386,472,579,717,901,1159,1545,2189,3477,7340], 30: [415,507,622,771,968,1245,1660,2351,3735,7884],
        31: [453,553,679,841,1056,1358,1810,2565,4073,8599], 32: [490,599,736,911,1144,1471,1961,2779,4413,9317],
        33: [528,646,793,981,1233,1585,2113,2994,4755,10039], 34: [567,693,850,1052,1322,1700,2266,3211,5099,10766],
        35: [605,740,908,1124,1412,1816,2421,3430,5447,11499], 36: [644,787,966,1197,1503,1933,2577,3651,5799,12242],
        37: [684,836,1026,1270,1596,2052,2736,3875,6155,12994], 38: [724,885,1086,1345,1690,2172,2896,4103,6517,13757],
        39: [765,935,1147,1421,1785,2295,3060,4335,6884,14534], 40: [807,986,1210,1498,1882,2420,3226,4571,7259,15325],
        41: [856,1046,1284,1590,1997,2568,3424,4851,7704,16264], 42: [905,1107,1358,1682,2113,2716,3622,5131,8149,17204],
        43: [955,1167,1433,1774,2229,2865,3821,5412,8596,18148], 44: [1005,1228,1508,1867,2345,3015,4020,5695,9045,19096],
        45: [1055,1290,1583,1960,2462,3166,4221,5980,9498,20052], 46: [1106,1352,1659,2054,2581,3318,4424,6268,9955,21016],
        47: [1158,1415,1736,2150,2701,3473,4630,6559,10418,21993], 48: [1210,1478,1814,2246,2822,3629,4838,6854,10886,22982],
        49: [1263,1543,1894,2345,2946,3788,5050,7154,11363,23988], 50: [1316,1609,1975,2445,3072,3949,5266,7460,11848,25012],
        51: [1384,1692,2077,2571,3230,4153,5538,7845,12459,26303], 52: [1453,1776,2179,2698,3390,4359,5812,8233,13077,27606],
        53: [1522,1861,2283,2827,3552,4567,6089,8626,13700,28923], 54: [1593,1946,2389,2958,3716,4778,6370,9024,14333,30258],
        55: [1664,2034,2496,3090,3882,4991,6655,9428,14974,31612], 56: [1736,2122,2605,3225,4051,5209,6945,9839,15627,32990],
        57: [1810,2213,2715,3362,4224,5431,7241,10258,16292,34395], 58: [1886,2305,2829,3502,4400,5657,7543,10686,16972,35830],
        59: [1963,2399,2945,3646,4580,5889,7852,11124,17667,37298], 60: [2042,2496,3063,3793,4765,6127,8169,11573,18380,38802],
        61: [2162,2643,3244,4016,5046,6487,8650,12254,19462,41086], 62: [2284,2792,3426,4242,5330,6853,9137,12944,20558,43399],
        63: [2408,2943,3612,4472,5618,7223,9631,13644,21670,45747], 64: [3040,3716,4560,5646,7094,9120,12160,17227,27361,57762],
        65: [3832,4684,5749,7117,8942,11497,15330,21717,34492,72817], 66: [4021,4914,6031,7467,9381,12062,16083,22784,36186,76392],
        67: [4213,5149,6320,7824,9830,12639,16852,23874,37917,80048], 68: [4410,5390,6615,8190,10290,13230,17640,24991,39691,83792],
        69: [4612,5637,6918,8566,10762,13837,18449,26136,41510,87632], 70: [4820,5891,7230,8951,11246,14459,19279,27312,43378,91577],
        71: [5037,6156,7555,9354,11752,15110,20147,28541,45330,95698], 72: [5264,6433,7895,9775,12281,15790,21053,29825,47370,100004],
        73: [5500,6723,8251,10215,12834,16500,22001,31168,49502,104505], 74: [5748,7025,8622,10674,13411,17243,22991,32570,51729,109207],
        75: [6007,7341,9010,11155,14015,18019,24025,34036,54057,114122], 76: [6277,7672,9415,11657,14645,18829,25106,35567,56489,119257],
        77: [6559,8017,9839,12181,15304,19677,26236,37168,59031,124624], 78: [6855,8378,10282,12729,15993,20562,27417,38840,61688,130232],
        79: [7163,8755,10744,13302,16713,21487,28650,40588,64464,136092], 80: [7485,9149,11228,13901,17465,22454,29940,42415,67365,142216],
        81: [7880,9631,11820,14634,18386,23638,31518,44651,70917,149715], 82: [8233,10062,12350,15289,19209,24697,32930,46651,74094,156422],
        83: [8590,10499,12885,15952,20042,25768,34358,48674,77306,163205], 84: [8950,10939,13425,16621,20882,26848,35798,50714,80546,170044],
        85: [9320,11391,13980,17308,21745,27958,37278,52811,83876,177074], 86: [9700,11855,14550,18013,22632,29098,38798,54964,87296,184294],
        87: [10090,12332,15135,18738,23542,30268,40358,57174,90806,191704], 88: [10490,10490,15735,19480,24475,31468,41958,59440,94406,199303],
        89: [10890,13310,16335,20223,25408,32668,43558,61707,98005,206903], 90: [11290,13799,16935,20966,26342,33868,45158,63974,101605,214503],
        91: [12901,15768,19352,23960,30103,38704,51605,73107,116111,245124], 92: [16059,19627,24008,29823,37470,48176,64235,90999,144528,305115],
        93: [14179,17330,21268,26332,33084,42536,56715,80346,127609,269396], 94: [22011,26902,33016,40877,51359,66032,88043,124728,198097,418205],
        95: [21294,26025,31940,39545,49685,63881,85174,120663,191642,404577], 96: [18991,23212,28487,35269,44313,56974,75965,107617,170921,360834],
        97: [24668,30150,37002,45812,57559,74004,98672,139785,222012,468691], 98: [27379,33463,41068,50846,63884,82137,109515,155147,246410,520198],
        99: [36473,44578,54710,67736,85104,109419,145892,206681,328258,692988], 100: [37643,46008,56464,69908,87833,112929,150571,213309,338786,715214],
        101: [43886,53639,65829,81503,102401,131659,178545,248689,394977,833840], 102: [50455,61667,75682,93702,117728,151364,201819,285910,454092,958639],
        103: [57456,90224,86184,106703,134063,172367,229823,325582,517101,1091658], 104: [64884,79303,97326,120499,151396,194653,259537,367677,583958,1232799],
        105: [67967,83071,101951,126225,158590,203902,271869,385147,611705,1291377], 106: [80468,98350,120703,149441,187760,241405,321874,455988,724216,1528901],
        107: [92392,112924,138588,171585,215582,277177,369569,523566,831530,1755452], 108: [105084,128437,157627,195157,245197,315253,420338,595478,945760,1996604],
        109: [118555,144901,177833,220174,276629,355666,474222,671814,1066999,2252553], 110: [130275,159226,195413,241940,303976,390826,521102,738227,1172479,2475233],
        111: [137238,167736,205857,254871,320222,411715,548953,777683,1235144,2607525], 112: [144215,176262,216322,267827,336501,432644,576859,817217,1297933,2740080],
        113: [151177,184771,226765,280756,352745,453530,604706,856667,1360589,2872354], 114: [158149,193293,237224,293706,369015,474447,632597,896178,1423342,3004834],
        115: [165114,201806,247672,306641,385267,495343,660458,935648,1486030,3137174], 116: [173588,212163,260382,322377,405038,520764,694351,983664,1562291,3298169],
        117: [182051,222507,273076,338094,424785,546152,728203,1031621,1638457,3458965], 118: [190519,232857,285779,353822,444545,571558,762078,1079610,1714675,3619869],
        119: [198987,243206,298480,369547,464302,596960,795947,1127591,1790880,3780748], 120: [207458,253560,311187,385279,484068,622373,829831,1175594,1867120,3941698],
        121: [218426,266965,327639,405648,509660,655277,873703,1237746,1965832,4150089], 122: [229396,280373,344094,426021,535257,688188,917584,1299910,2064564,4358523],
        123: [240361,293775,360542,446386,560843,721084,961446,1362048,2163253,4566868], 124: [251328,307179,376992,466753,586433,753985,1005313,1424194,2261955,4775238],
        125: [262290,320576,393434,487109,612009,786869,1049158,1486308,2360606,4983502], 126: [273265,333991,409898,507493,637619,819796,1093061,1548504,2459388,5192042],
        127: [284236,347399,426354,527866,663217,852707,1136943,1610670,2558122,5400480], 128: [295194,360793,442791,548218,688786,885583,1180777,1672767,2656748,5608690],
        129: [306162,374198,459243,568586,714377,918485,1224647,1734917,2755456,5817074], 130: [317133,387606,475699,588960,739976,951398,1268530,1797084,2854193,6025518],
        131: [333101,407123,499651,618615,777235,999302,1332402,1887570,2997905,6328911], 132: [349074,426647,523612,648281,814507,1047223,1396298,1978089,3141670,6632415],
        133: [365034,446153,547551,677920,851746,1095102,1460136,2068526,3285306,6935646], 134: [381003,465670,571504,707577,889007,1143009,1524011,2159016,3429026,7239054],
        135: [396976,485193,595464,737241,926278,1190928,1587905,2249531,3572785,7542547], 136: [437949,535271,656924,813335,1021882,1313848,1751798,2481713,3941544,8321038],
        137: [478917,585343,718376,889418,1117474,1436752,1915669,2713864,4310255,9099427], 138: [519873,635401,779810,965479,1213038,1559620,2079494,2945949,4678860,9877594],
        139: [560849,685482,841274,1041577,1308648,1682547,2243396,3178144,5047641,10656131], 140: [601822,735560,902733,1117670,1404252,1805467,2407289,3410326,5416400,11434622]
    }

    # Dynamically scale SP_GAP_TABLE based on actual server EXP in leveldata (column 'player')
    for lvl in range(1, 141):
        if lvl in SP_GAP_TABLE and lvl in BASE_EXP_TABLE and lvl in server_exp_by_lvl:
            base_exp = BASE_EXP_TABLE[lvl]
            srv_exp = server_exp_by_lvl[lvl]
            if base_exp > 0 and srv_exp > 0 and srv_exp != base_exp:
                ratio = float(srv_exp) / float(base_exp)
                SP_GAP_TABLE[lvl] = [int(round(sp * ratio)) for sp in SP_GAP_TABLE[lvl]]

    remaining_ratio = 1.0 - (cur_perc / 100.0)

    def get_sp_for_gap(target_gap):
        total = 0.0
        for lvl in range(start_lvl, max_lvl):
            eff_gap = max(0, min(lvl - start_mastery_lvl, 9))
            if eff_gap >= target_gap:
                eff_gap = target_gap
            if lvl in SP_GAP_TABLE:
                sp_for_this_lvl = SP_GAP_TABLE[lvl][eff_gap]
                if lvl == start_lvl:
                    sp_for_this_lvl *= remaining_ratio
                total += sp_for_this_lvl
        return total

    base_gap = -1
    for g in range(10):
        if get_sp_for_gap(g) >= sp_needed:
            base_gap = g
            break

    if base_gap == -1:
        sp_gainable = get_sp_for_gap(9)
        res1 = f"{sp_needed} SP Needed, {int(sp_gainable)} SP will be Gained till Lvl {max_lvl} with Gap 9."
        res2 = "Warning: Gap 9 is not enough to reach the required SP!"
    elif base_gap == 0:
        sp_gainable = get_sp_for_gap(0)
        res1 = f"{sp_needed} SP Needed, {int(sp_gainable)} SP will be Gained till Lvl {max_lvl} with Gap 0."
        res2 = "You can stay on Gap 0 the entire time."
    else:
        pre_gap = base_gap
        gap = base_gap - 1
        sp_gainable = get_sp_for_gap(gap)
        gap_change_lvl = start_lvl - 1

        while sp_needed > sp_gainable and gap_change_lvl < max_lvl:
            gap_change_lvl += 1
            eff_gap_lower = max(0, min(gap_change_lvl - start_mastery_lvl, 9))
            if eff_gap_lower >= gap:
                eff_gap_lower = gap
            eff_gap_higher = max(0, min(gap_change_lvl - start_mastery_lvl, 9))
            if eff_gap_higher >= pre_gap:
                eff_gap_higher = pre_gap

            if eff_gap_higher > eff_gap_lower and gap_change_lvl in SP_GAP_TABLE:
                diff = SP_GAP_TABLE[gap_change_lvl][eff_gap_higher] - SP_GAP_TABLE[gap_change_lvl][eff_gap_lower]
                if gap_change_lvl == start_lvl:
                    diff *= remaining_ratio
                sp_gainable += diff

        eff_gap_pre = max(0, min(gap_change_lvl - start_mastery_lvl, 9))
        if eff_gap_pre >= pre_gap:
            eff_gap_pre = pre_gap

        lvl_sp_full = SP_GAP_TABLE.get(gap_change_lvl, [0]*10)[eff_gap_pre]
        if gap_change_lvl == start_lvl:
            lvl_sp_remaining = lvl_sp_full * remaining_ratio
        else:
            lvl_sp_remaining = lvl_sp_full

        if lvl_sp_remaining > 0:
            percent_of_remaining = 100.0 - ((sp_gainable - sp_needed) / (lvl_sp_remaining / 100.0))
        else:
            percent_of_remaining = 0.0

        if gap_change_lvl == start_lvl:
            absolute_percent = cur_perc + (percent_of_remaining / 100.0 * (100.0 - cur_perc))
        else:
            absolute_percent = percent_of_remaining

        res1 = f"{sp_needed} SP Needed, {int(sp_gainable)} SP will be Gained till Lvl {max_lvl} with Gap {pre_gap}."
        res2 = f"On lvl {gap_change_lvl} with {absolute_percent:.2f} % change to Gap {gap}"

    QtBind.setText(tab2, calc_result_label1, res1.ljust(110))
    QtBind.setText(tab2, calc_result_label2, res2.ljust(110))

# ============================================================
# Auto Buy Items & Town Loop Gold Calculation
# ============================================================
def _buy_items_db_path(client_path):
    return find_client_db3_path(client_path)

def _buy_items_inventory_count(item_id=0, item_servername=''):
    """Count total quantity of an item across all inventory slots (including split stacks)."""
    total_count = 0
    target_id = int(item_id or 0)
    target_sn = str(item_servername or '').strip().upper()
    try:
        inventory = get_inventory() or {}
        for entry in inventory.get('items') or []:
            if not entry:
                continue
            matched = False
            if target_id > 0:
                for key in ('model', 'id', 'item_id'):
                    try:
                        if int(entry.get(key, -1)) == target_id:
                            matched = True
                            break
                    except Exception:
                        pass
            if not matched and target_sn:
                entry_sn = str(entry.get('servername') or '').strip().upper()
                if not entry_sn:
                    try:
                        model_id = int(entry.get('model', 0) or 0)
                        if model_id > 0:
                            item_data = get_item(model_id) or {}
                            entry_sn = str(item_data.get('servername') or '').strip().upper()
                    except Exception:
                        entry_sn = ''
                if entry_sn and entry_sn == target_sn:
                    matched = True
            if matched:
                total_count += max(1, int(entry.get('quantity', 1) or 1))
    except Exception:
        pass
    return total_count

def _get_town_loop_gold_needed(db_path_data):
    try:
        char_name = get_character_name()
        server_name = get_server_name()
        char_data = get_character_data()
        if not char_name or not server_name or not char_data:
            return 0

        char_level = int(char_data.get('level', 0))
        char_db_path = os.path.join(get_config_dir(), f"{server_name}_{char_name}.db3")
        if not os.path.exists(char_db_path):
            return 0

        conn_char = sqlite3.connect(char_db_path)
        conn_char.row_factory = sqlite3.Row
        town_items = conn_char.execute(
            "SELECT id, item_servername, quantity FROM town WHERE enabled = 1 AND quantity > 0 AND from_level IN (0, ?)",
            (char_level,)
        ).fetchall()
        conn_char.close()

        if not town_items:
            return 0

        total_gold_needed = 0
        conn_data = sqlite3.connect(db_path_data) if (db_path_data and os.path.exists(db_path_data)) else None
        try:
            for t_item in town_items:
                item_id = int(t_item['id'] or 0)
                item_sn = str(t_item['item_servername'] or '').strip()
                target_qty = int(t_item['quantity'] or 0)

                if item_id <= 0 and conn_data and item_sn:
                    row_id = conn_data.execute("SELECT id FROM items WHERE servername = ? LIMIT 1", (item_sn,)).fetchone()
                    if row_id and row_id[0]:
                        item_id = int(row_id[0])

                current_qty = _buy_items_inventory_count(item_id, item_sn)

                if target_qty > current_qty:
                    if item_sn in ('ITEM_ETC_SCROLL_RETURN_01', 'ITEM_ETC_SCROLL_RETURN_02', 'ITEM_ETC_SCROLL_RETURN_03'):
                        target_qty += 1
                    needed_qty = target_qty - current_qty

                    price = _buy_items_get_price(item_id)
                    if price <= 0 and conn_data and item_sn:
                        row_price = conn_data.execute("SELECT price FROM items WHERE servername = ? LIMIT 1", (item_sn,)).fetchone()
                        if row_price and row_price[0]:
                            price = int(row_price[0])

                    if price > 0:
                        total_gold_needed += (needed_qty * price)
        finally:
            if conn_data:
                conn_data.close()

        return total_gold_needed
    except Exception as ex:
        log('%s: Error calculating town loop gold: %s' % (Plugin, ex))
        return 0

def _buy_items_get_gold():
    try:
        data = get_character_data() or {}
        return int(data.get('gold', data.get('gold_amount', 0)) or 0)
    except Exception:
        return 0

def _buy_items_get_price(item_id):
    try:
        item_id = int(item_id or 0)
        if item_id <= 0:
            return 0
        item_data = get_item(item_id) or {}
        price = item_data.get('price', 0)
        return max(0, int(price or 0))
    except Exception:
        return 0

def _buy_items_category(servername):
    name = str(servername or '').upper()
    if '_SHIELD_' in name:
        return 'Shield'
    if any(token in name for token in ('_RING_', '_EARRING_', '_NECKLACE_')):
        return 'Accessory'
    if any(token in name for token in ('_HEAVY_', '_LIGHT_', '_CLOTHES_', '_ARMOR_', '_GARMENT_')):
        return 'Armor'
    if any(token in name for token in ('_SWORD_', '_BLADE_', '_SPEAR_', '_TWOHAND_', '_AXE_', '_BOW_', '_CROSSBOW_', '_DAGGER_', '_TSTAFF_', '_STAFF_', '_HARP_', '_TANK_', '_DARKSTAFF_')):
        return 'Weapon'
    return 'Other'

def _buy_items_item_gender(servername):
    name = str(servername or '').upper()
    if name.startswith(('ITEM_CH_M_', 'ITEM_EU_M_')):
        return 'Male'
    if name.startswith(('ITEM_CH_W_', 'ITEM_EU_W_')):
        return 'Female'
    return None

def _buy_items_character_gender(equipped_items):
    for _slot, item_data, entry in equipped_items:
        name = str(item_data.get('servername') or entry.get('servername') or '')
        gender = _buy_items_item_gender(name)
        if gender:
            return gender
    try:
        data = get_character_data() or {}
        for key in ('gender', 'sex', 'char_gender', 'character_gender'):
            value = str(data.get(key, '')).strip().lower()
            if value in ('m', 'male', '0', 'man'):
                return 'Male'
            if value in ('w', 'f', 'female', '1', 'woman'):
                return 'Female'
    except Exception:
        pass
    return None

def _buy_items_count_in_inventory(item_name, item_id=0):
    name_upper = str(item_name or '').strip().upper()
    if not name_upper:
        return 0
    count = 0
    try:
        inv = get_inventory() or {}
        items_list = inv.get('items') or []
        for entry in items_list:
            if not entry:
                continue
            matched = False
            if item_id > 0:
                for key in ('model', 'id', 'item_id'):
                    try:
                        if int(entry.get(key, -1)) == item_id:
                            matched = True
                            break
                    except Exception:
                        pass
            if not matched:
                entry_sn = str(entry.get('servername') or '').strip().upper()
                if not entry_sn:
                    try:
                        data = get_item(int(entry.get('model', 0))) or {}
                        entry_sn = str(data.get('servername') or '').strip().upper()
                    except Exception:
                        pass
                if entry_sn == name_upper:
                    matched = True
            if matched:
                count += max(1, int(entry.get('quantity', 1) or 1))
    except Exception:
        pass
    return count

def _buy_items_log_purchased(char_key, item_name):
    item_name = str(item_name or '').strip()
    if not item_name or item_name.isdigit():
        return False
    if not char_key:
        char_key = get_character_key()
    settings = character_settings.get(char_key) if char_key else None
    if not isinstance(settings, dict):
        return False
    bought = settings.setdefault('bought_items', [])
    name_upper = item_name.upper()
    max_allowed = _buy_items_max_allowed(name_upper)
    current_count = sum(1 for v in bought if str(v or '').strip().upper() == name_upper)
    if current_count < max_allowed:
        bought.append(item_name)
        save_character_file(char_key)
        if char_key == current_character:
            save_config()
        log('%s: Buy items: Logged purchase of %s (%d/%d) for character.' %
            (Plugin, item_name, current_count + 1, max_allowed))
        return True
    return False

def _buy_items_find_upgrades(db_path, race, char_level, mastery_level=None, bought_item_ids=None, char_key=None):
    bought_values = [str(v).strip() for v in (bought_item_ids or []) if str(v).strip()]
    bought_item_counts = {}
    for v in bought_values:
        if not v.isdigit():
            v_u = v.upper()
            bought_item_counts[v_u] = bought_item_counts.get(v_u, 0) + 1
    legacy_bought_ids = [int(v) for v in bought_values if v.isdigit() and int(v) > 0]
    inv = get_inventory() or {}
    items = inv.get('items') or []
    equipped = []
    for slot in range(min(13, len(items))):
        if slot == 8 or not items[slot]:
            continue
        entry = items[slot]
        try:
            item_data = get_item(int(entry.get('model', 0))) or {}
            if int(item_data.get('tid1', -1)) == 1:
                equipped.append((slot, item_data, entry))
        except Exception:
            continue
    if not equipped:
        return []
    character_gender = _buy_items_character_gender(equipped)

    bag_item_counts = {}
    for entry in items[13:]:
        if not entry:
            continue
        try:
            bag_data = get_item(int(entry.get('model', 0))) or {}
            bag_servername = str(bag_data.get('servername') or entry.get('servername') or '').strip().upper()
            if bag_servername:
                bag_item_counts[bag_servername] = bag_item_counts.get(bag_servername, 0) + max(1, int(entry.get('quantity', 1) or 1))
        except Exception:
            continue

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    upgrades = {}
    planned_item_counts = {}
    try:
        if legacy_bought_ids:
            placeholders = ','.join('?' for _ in legacy_bought_ids)
            try:
                legacy_rows = conn.execute('SELECT id, servername FROM items WHERE id IN (%s)' % placeholders,
                                           tuple(legacy_bought_ids)).fetchall()
                id_to_sn = {int(r['id']): str(r['servername'] or '').strip().upper() for r in legacy_rows if r['servername']}
                for lid in legacy_bought_ids:
                    sn = id_to_sn.get(lid)
                    if sn:
                        bought_item_counts[sn] = bought_item_counts.get(sn, 0) + 1
            except Exception:
                pass
        for slot, current, equipped_entry in equipped:
            tid = (int(current.get('tid1', -1)), int(current.get('tid2', -1)), int(current.get('tid3', -1)))
            current_level = int(current.get('level', 0))
            race_pattern = '%_CH_%' if race == 'Chinese' else '%_EU_%'
            current_name = str(current.get('servername') or equipped_entry.get('servername') or '')
            slot_category = _buy_items_category(current_name)
            if race == 'Europe' and slot_category == 'Armor':
                slot_allowed_level = int(mastery_level if mastery_level is not None else 0)
            else:
                slot_allowed_level = int(char_level)
            rows = conn.execute("""
                SELECT DISTINCT a.id, a.servername, a.name, a.level, a.tid1, a.tid2, a.tid3
                FROM items a
                INNER JOIN npcgoods b ON a.id = b.item
                INNER JOIN monsters c ON b.model = c.id
                WHERE a.tid1=? AND a.tid2=? AND a.tid3=?
                  AND a.level<=? AND a.servername LIKE ?
                  AND (c.servername LIKE 'NPC_%_SMITH%'
                    OR c.servername LIKE 'NPC_%_ARMOR%'
                    OR c.servername LIKE 'NPC_%_ACCESSORY%')
                ORDER BY a.level DESC
            """, (tid[0], tid[1], tid[2], slot_allowed_level, race_pattern)).fetchall()

            best_item = None
            for row in rows:
                servername = str(row['servername'] or '').strip()
                servername_u = servername.upper()
                max_allowed = _buy_items_max_allowed(servername_u)
                already_used = bought_item_counts.get(servername_u, 0) + planned_item_counts.get(servername_u, 0)
                if already_used >= max_allowed:
                    continue
                if race == 'Chinese' and '_CH_' not in servername:
                    continue
                if race == 'Europe' and '_EU_' not in servername:
                    continue
                if slot_category == 'Armor':
                    required_gender = _buy_items_item_gender(current_name) or character_gender
                    candidate_gender = _buy_items_item_gender(servername)
                    if required_gender and candidate_gender != required_gender:
                        continue
                    if candidate_gender and not required_gender:
                        continue
                best_item = dict(row)
                break

            replace = bool(best_item and int(best_item.get('level', 0)) > current_level)
            if replace:
                candidate_key = str(best_item.get('servername') or '').strip().upper()
                if candidate_key and bag_item_counts.get(candidate_key, 0) > 0:
                    bag_item_counts[candidate_key] -= 1
                    planned_item_counts[candidate_key] = planned_item_counts.get(candidate_key, 0) + 1
                    if char_key:
                        _buy_items_log_purchased(char_key, candidate_key)
                    log('%s: Buy items: %s is already in inventory; skipping purchase for slot %d.' % (Plugin, best_item.get('name') or best_item.get('servername'), slot))
                    continue
                current_label = '%s Lv.%d' % (current.get('name') or current.get('servername') or 'Unknown', current_level)
                best_label = '%s Lv.%s' % (best_item.get('name') or best_item.get('servername') or 'Unknown', best_item.get('level'))
                log('%s: Debug: Current=(%s) Buyable=(%s)' % (Plugin, current_label, best_label))
                best_item['slot'] = slot
                best_item['current_level'] = current_level
                upgrades[slot] = best_item
                planned_item_counts[candidate_key] = planned_item_counts.get(candidate_key, 0) + 1

        available = {}
        for candidate in upgrades.values():
            rows = conn.execute("""
                SELECT DISTINCT z.name AS zone_name, p.region
                FROM npcgoods g
                JOIN monsters c ON c.id = g.model
                JOIN npcpos p ON p.id = c.id
                JOIN zones z ON z.id = p.region
                WHERE g.item = ?
                  AND (c.servername LIKE 'NPC_%_SMITH%'
                    OR c.servername LIKE 'NPC_%_ARMOR%'
                    OR c.servername LIKE 'NPC_%_ACCESSORY%')
            """, (int(candidate['id']),)).fetchall()
            towns = set()
            for row in rows:
                region = int(row['region'])
                town = BUY_REGION_TOWN.get(region)
                if not town:
                    zn = str(row['zone_name'] or '').lower()
                    if 'donwhang' in zn: town = 'Donwhang'
                    elif zn == 'jangan': town = 'Jangan'
                    elif 'hotan' in zn: town = 'Hotan'
                    elif 'samarkand' in zn: town = 'Samarkand'
                    elif 'constantinople' in zn: town = 'Constantinople'
                    elif 'alexandria' in zn: town = 'Alexandria (North)' if region == 23603 else 'Alexandria (South)'
                if town:
                    towns.add(town)
            available[int(candidate['id'])] = towns
        for slot, candidate in list(upgrades.items()):
            candidate['towns'] = available.get(int(candidate['id']), set())
            if not candidate['towns']:
                del upgrades[slot]
    finally:
        conn.close()
    return list(upgrades.values())

def _buy_items_make_script(upgrades, startpos):
    town_order = ['Jangan', 'Donwhang', 'Hotan', 'Samarkand', 'Constantinople',
                  'Alexandria (South)', 'Alexandria (North)']
    town_scores = {
        town: sum(1 for item in upgrades if town in item.get('towns', set()))
        for town in town_order
    }
    selected_town = max(town_order, key=lambda town: town_scores[town]) if town_order else None
    if not selected_town or town_scores.get(selected_town, 0) == 0:
        return []

    town_routes = {
        'Constantinople_1': [
            'path,26959,-10636,2598,80',
            'walk,26959,-10627,2583,80',
            'wait,1500',
            'DoStorage',
            'walk,26959,-10631,2589,80',
            'walk,26959,-10641,2603,81',
            'walk,26959,-10651,2617,80',
            'walk,26959,-10662,2632,80',
            'walk,26959,-10667,2639,83',
            'wait,500',
            'DoBlacksmith',
            'walk,26959,-10673,2646,83',
        ],
        'Constantinople_2': [
            'walk,26959,-10680,2643,83',
            'walk,26959,-10695,2635,79',
            'walk,26959,-10714,2624,79',
            'walk,26959,-10730,2616,79',
            'walk,26959,-10739,2610,82',
            'walk,26959,-10749,2605,83',
        ],
        'Constantinople_3': [
            'walk,26959,-10747,2602,83',
            'walk,26959,-10737,2591,79',
            'walk,26959,-10727,2578,80',
            'walk,26959,-10717,2565,83',
            'walk,26959,-10705,2550,80',
            'walk,26959,-10695,2538,80',
            'walk,26959,-10687,2528,80',
            'walk,26959,-10683,2523,80',
        ],
        'Donwhang_1': [
            'path,26265,3567,1999,-106',
            'walk,26265,3574,1992,-106',
            'wait,1500',
            'DoStorage',
            'walk,26265,3568,2001,-106',
            'walk,26265,3564,2021,-106',
            'walk,26265,3567,2033,-106',
            'wait,500',
            'DoBlacksmith',
            'walk,26265,3571,2040,-106',
        ],
        'Donwhang_2': [
            'walk,26265,3569,2033,-106',
            'walk,26265,3570,2023,-106',
            'walk,26265,3573,2011,-106',
        ],
        'Donwhang_3': [
            'walk,26265,3559,2007,-106',
            'walk,26265,3544,2003,-106',
            'walk,26265,3527,1998,-105',
            'walk,26265,3514,1995,-104',
        ],
        'Hotan_1': [
            'path,23687,96,53,244',
            'walk,23687,102,56,244',
            'wait,1500',
            'DoStorage',
            'walk,23687,96,58,244',
            'walk,23687,87,63,244',
            'walk,23687,73,69,244',
            'walk,23687,62,73,243',
            'wait,500',
            'DoBlacksmith',
            'walk,23687,52,75,243',
        ],
        'Hotan_2': [
            'walk,23687,54,67,243',
            'walk,23687,56,54,250',
            'walk,23687,60,41,244',
            'walk,23687,62,28,243',
            'walk,23687,59,20,243',
        ],
        'Hotan_3': [
            'walk,23687,65,15,243',
            'walk,23687,72,8,243',
            'walk,23431,84,-1,243',
        ],
        'Jangan_1': [
            'path,25000,6433,1073,-32',
            'walk,25000,6432,1064,-32',
            'walk,25000,6432,1062,-32',
            'wait,1500',
            'DoStorage',
            'walk,25000,6427,1067,-32',
            'walk,25000,6415,1076,-32',
            'walk,25000,6405,1083,-33',
            'walk,25000,6393,1093,-29',
            'walk,25000,6386,1097,0',
            'walk,25000,6383,1098,0',
            'wait,500',
            'DoBlacksmith',
            'walk,25000,6373,1099,0',
        ],
        'Jangan_2': [
            'walk,25000,6373,1090,0',
            'walk,25000,6372,1078,0',
            'walk,25000,6371,1069,0',
        ],
        'Jangan_3': [
            'walk,25000,6377,1068,0',
            'walk,25000,6386,1068,0',
            'walk,25000,6401,1068,-32',
            'walk,25000,6420,1068,-32',
            'walk,25000,6444,1068,-32',
            'walk,25000,6472,1067,-32',
            'walk,25000,6482,1068,0',
            'walk,25000,6499,1068,0',
        ],
        'Samarkand_1': [
            'path,27244,-5143,2817,180',
            'walk,27244,-5132,2805,180',
            'wait,1500',
            'DoStorage',
            'walk,27244,-5134,2811,180',
            'walk,27244,-5145,2832,180',
            'walk,27244,-5155,2853,180',
            'walk,27244,-5163,2870,192',
            'walk,27500,-5173,2892,192',
            'walk,27500,-5180,2908,192',
            'walk,27499,-5189,2924,180',
            'walk,27499,-5195,2942,180',
            'walk,27499,-5196,2948,182',
            'wait,500',
            'DoBlacksmith',
            'walk,27500,-5198,2957,180',
        ],
        'Samarkand_2': [
            'walk,27500,-5202,2948,184',
            'walk,27500,-5210,2935,186',
            'walk,27500,-5219,2924,186',
            'walk,27500,-5230,2916,184',
            'walk,27500,-5243,2914,180',
        ],
        'Samarkand_3': [
            'walk,27500,-5241,2908,180',
            'walk,27500,-5237,2898,180',
            'walk,27243,-5229,2877,180',
            'walk,27243,-5224,2864,180',
            'walk,27243,-5217,2849,180',
            'walk,27243,-5212,2836,180',
        ],
    }


    selected_upgrades = [item for item in upgrades if selected_town in item.get('towns', set())]
    categories = {'WeaponShield': [], 'Armor': [], 'Accessory': []}
    for item in selected_upgrades:
        try:
            item_id = int(item.get('id', 0))
        except Exception:
            continue
        servername = str(item.get('servername') or '').strip()
        if item_id <= 0 or not servername:
            continue
        category = _buy_items_category(servername)
        if category in ('Weapon', 'Shield'):
            categories['WeaponShield'].append({'id': item_id, 'servername': servername})
        elif category == 'Armor':
            categories['Armor'].append({'id': item_id, 'servername': servername})
        elif category == 'Accessory':
            categories['Accessory'].append({'id': item_id, 'servername': servername})

    segment_keys = ['%s_%d' % (selected_town, n) for n in (1, 2, 3) if '%s_%d' % (selected_town, n) in town_routes]
    if not segment_keys:
        return []
    segments = []
    for key in segment_keys:
        route_lines = list(town_routes[key])
        endpoint = None
        for line in reversed(route_lines):
            if line.startswith('walk,'):
                parts = line.split(',')
                try:
                    endpoint = (int(parts[1]), float(parts[2]), float(parts[3]))
                except Exception:
                    endpoint = None
                break
        segments.append({'name': key, 'lines': route_lines, 'endpoint': endpoint})
    return {
            'town': selected_town,
            'segments': segments,
            'categories': categories,
            'candidate_items': [{'id': int(i['id']), 'servername': str(i.get('servername') or '')}
                                for i in selected_upgrades if i.get('id') is not None]
        }

def _buy_items_after_teleport():
    global buy_items_state
    if not buy_items_enabled or buy_items_state:
        return
    if not _bot_is_running():
        return
    try:
        char = get_character_data() or {}
        pos = get_position() or {}
        current_region = int(pos.get('region', char.get('region', 0)) or 0)
        if current_region not in BUY_REGION_TOWN:
            return

        client = get_client() or {}
        race = get_character_race()
        if race not in ('Chinese', 'Europe'):
            log('%s: Buy items: could not determine race.' % Plugin)
            return
        inventory = get_inventory() or {}
        equip = (inventory.get('items') or [])
        if not any(item for slot, item in enumerate(equip[:13]) if slot != 8):
            return
        char_level = int(char.get('level', 0))
        mastery_level = 0
        if race == 'Europe':
            masteries = get_mastery() or {}
            mastery_level = max([int(m.get('level', 0)) for m in masteries.values()] or [0])
        db_path = _buy_items_db_path(client.get('path', ''))
        if not db_path:
            return
        char_key = get_character_key(char.get('name'))
        char_settings = character_settings.get(char_key, get_default_character_settings())
        bought_item_ids = char_settings.get('bought_items', [])

        legacy_ids = []
        for value in bought_item_ids:
            text_value = str(value or '').strip()
            if text_value.isdigit() and int(text_value) > 0:
                legacy_ids.append(int(text_value))
        if legacy_ids:
            try:
                conn = sqlite3.connect(db_path)
                placeholders = ','.join('?' for _ in legacy_ids)
                rows = conn.execute('SELECT id, servername FROM items WHERE id IN (%s)' % placeholders,
                                    tuple(legacy_ids)).fetchall()
                conn.close()
                id_to_name = {int(row[0]): str(row[1] or '').strip() for row in rows}
                migrated_names = []
                for value in bought_item_ids:
                    text_value = str(value or '').strip()
                    if text_value.isdigit():
                        name = id_to_name.get(int(text_value), '')
                    else:
                        name = text_value
                    name_u = name.strip().upper()
                    if name and not name.isdigit():
                        max_allowed = _buy_items_max_allowed(name_u)
                        current_count = sum(1 for v in migrated_names if v.strip().upper() == name_u)
                        if current_count < max_allowed:
                            migrated_names.append(name)
                char_settings['bought_items'] = migrated_names
                bought_item_ids = migrated_names
                save_character_file(char_key)
                if char_key == current_character:
                    save_config()
            except Exception as migration_error:
                log('%s: Buy items: could not migrate old bought_items IDs: %s' % (Plugin, migration_error))

        upgrades = _buy_items_find_upgrades(db_path, race, char_level, mastery_level, bought_item_ids, char_key=char_key)
        if not upgrades:
            log('%s: Buy items: no higher NPC equipment available within character/mastery level limits.' % Plugin)
            return
        startpos = (current_region, int(pos.get('x', char.get('x', 0))), int(pos.get('y', char.get('y', 0))), int(pos.get('z', 0)))
        plan = _buy_items_make_script(upgrades, startpos)
        if not plan:
            log('%s: Buy items: no suitable town/vendor route found.' % Plugin)
            return

        total = sum(len(items) for items in plan['categories'].values())
        buy_items_state = {
            'phase': 'stop_wait', 'started': time.time(), 'watchdog_started': time.time(),
            'last_stop_request': time.time(), 'plan': plan, 'segment_index': 0,
            'buy_index': 0, 'buy_waiting': False,
            'character_key': get_character_key(char.get('name')),
            'town': plan['town'],
        }
        log('%s: Buy items: %d upgrade item(s) found for %s; stopping bot.' % (Plugin, total, plan['town']))
        stop_bot()
    except Exception as ex:
        buy_items_state = None
        log('%s: Buy items: preparation failed: %s' % (Plugin, ex))

def _buy_items_loop():
    global buy_items_state
    if not buy_items_state:
        return
    state = buy_items_state
    now = time.time()
    plan = state.get('plan') or {}

    if state.get('phase') not in ('restart_script', 'restart_wait_teleport', 'restart_final_wait') and now - state.get('watchdog_started', now) >= 120.0:
        log('%s: Buy items: 120-second timeout; jumping to Restartbot.' % Plugin)
        state['phase'] = 'restart_script'
        state['started'] = now

    def save_if_in_inventory(item, expected_quantity=1):
        item_id = int(item.get('id', 0) or 0)
        item_name = str(item.get('servername') or '').strip()
        if item_id <= 0 or not item_name:
            return False
            
        name_upper = item_name.upper()
        max_allowed = _buy_items_max_allowed(name_upper)
        inv_count = _buy_items_count_in_inventory(item_name, item_id)
        if inv_count > 0:
            key = state.get('character_key')
            settings = character_settings.get(key) if key else None
            if isinstance(settings, dict):
                bought = settings.setdefault('bought_items', [])
                current_count = sum(1 for v in bought if str(v or '').strip().upper() == name_upper)
                target_count = min(inv_count, max_allowed)
                added_any = False
                while current_count < target_count:
                    bought.append(item_name)
                    current_count += 1
                    added_any = True
                    log('%s: Buy items: confirmed %s in inventory (%d/%d); saved servername.' %
                        (Plugin, item_name, current_count, max_allowed))
                if added_any:
                    save_character_file(key)
                    if key == current_character:
                        save_config()
            return True
        return False

    phase = state.get('phase')
    if phase == 'stop_wait':
        if _bot_is_running():
            if now - state.get('last_stop_request', 0) >= 2.0:
                stop_bot()
                state['last_stop_request'] = now
            return
        if now - state.get('started', now) >= 1.0:
            state['phase'] = 'start_segment'

    elif phase == 'start_segment':
        segments = plan.get('segments', [])
        idx = state.get('segment_index', 0)
        if idx >= 3 or idx >= len(segments):
            state['phase'] = 'restart_delay'
            state['started'] = now
            return
        segment = segments[idx]
        try:
            start_script('\n'.join(segment.get('lines', [])))
            state['active_segment'] = segment
            state['phase'] = 'wait_endpoint'
            state['started'] = now
            state['last_position_check'] = 0.0
            log('%s: Buy items: started %s.' % (Plugin, segment.get('name', 'Town segment')))
        except Exception as ex:
            log('%s: Buy items: could not start %s: %s' % (Plugin, segment.get('name', 'Town segment'), ex))
            state['phase'] = 'restart_script'
            state['started'] = now

    elif phase == 'wait_endpoint':
        if now - state.get('last_position_check', 0.0) < 0.5:
            return
        state['last_position_check'] = now
        segment = state.get('active_segment') or {}
        endpoint = segment.get('endpoint')
        pos = get_position() or {}
        arrived = False
        if endpoint:
            try:
                arrived = (int(pos.get('region', 0)) == endpoint[0] and
                           abs(float(pos.get('x', 0)) - endpoint[1]) <= 3 and
                           abs(float(pos.get('y', 0)) - endpoint[2]) <= 3)
            except Exception:
                arrived = False

        if arrived:
            state['phase'] = 'endpoint_delay'
            state['started'] = now
            log('%s: Buy items: %s endpoint reached (X/Y tolerance +/-3); preparing to buy in 2 seconds.' %
                (Plugin, segment.get('name', 'Town segment')))
        elif now - state.get('started', now) > 120.0:
            # 120 seconds timeout if target not reached
            log('%s: Buy items: %s timeout (120s) reached before endpoint; continuing.' % (Plugin, segment.get('name', 'Town segment')))
            state['phase'] = 'endpoint_delay'
            state['started'] = now

    elif phase == 'endpoint_delay':
        if now - state.get('started', now) < 2.0:
            return
        idx = state.get('segment_index', 0)
        category_by_segment = ['WeaponShield', 'Armor', 'Accessory']
        segment = state.get('active_segment') or {}
        endpoint = segment.get('endpoint') or (0, 0, 0)

        # Region check removed since phBot paths independently

        try:
            db_path = _buy_items_db_path((get_client() or {}).get('path', ''))
            if globals().get('buy_keep_town_gold_enabled', False):
                town_gold_needed = _get_town_loop_gold_needed(db_path)
                actual_threshold = max(BUY_GOLD_THRESHOLD, town_gold_needed)
                log('%s: Buy items: Town Loop Gold needed: %d, Manual Threshold: %d -> Active: %d' %
                    (Plugin, town_gold_needed, BUY_GOLD_THRESHOLD, actual_threshold))
            else:
                actual_threshold = BUY_GOLD_THRESHOLD
        except Exception:
            actual_threshold = BUY_GOLD_THRESHOLD

        state['dynamic_threshold'] = actual_threshold
        state['category'] = category_by_segment[idx]
        state['buy_index'] = 0
        state['buy_waiting'] = False
        state['simulated_gold'] = _buy_items_get_gold()
        state['phase'] = 'buy_category'

    elif phase == 'buy_category':
        category = state.get('category')
        items = (plan.get('categories') or {}).get(category, [])
        idx = state.get('buy_index', 0)

        if idx >= len(items):
            state['phase'] = 'next_segment'
            return

        item = items[idx]
        price = _buy_items_get_price(item.get('id', 0))
        active_threshold = state.get('dynamic_threshold', BUY_GOLD_THRESHOLD)

        if state.get('buy_waiting'):
            if now - state.get('started', now) < 8.0:
                return
            state['simulated_gold'] -= price
            log('%s: Buy items: wait finished, simulated gold reduced. Moving to next item.' % Plugin)
            bought_item_entry = dict(item)
            state.setdefault('purchased_items', []).append(bought_item_entry)
            _buy_items_log_purchased(state.get('character_key'), bought_item_entry.get('servername'))
            state['buy_index'] = idx + 1
            state['buy_waiting'] = False
            state['started'] = now
            return

        gold = state.get('simulated_gold', 0)
        if gold >= price + active_threshold:
            try:
                start_script('buy,%s,1' % item.get('servername', ''))
                log('%s: Buy items: started buy for %s (simulated gold=%d, price=%d, threshold=%d).' %
                    (Plugin, item.get('servername', ''), gold, price, active_threshold))
                state['buy_waiting'] = True
                state['started'] = now
            except Exception as ex:
                log('%s: Buy items: failed to start buy for %s: %s' % (Plugin, item.get('servername', ''), ex))
                state['buy_index'] = idx + 1
        else:
            log('%s: Buy items: insufficient gold for %s (needs %d + threshold %d).' %
                (Plugin, item.get('servername', ''), price, active_threshold))
            state['buy_index'] = idx + 1

    elif phase == 'next_segment':
        categories = plan.get('categories', {})
        category_by_segment = ['WeaponShield', 'Armor', 'Accessory']
        current_seg_idx = state.get('segment_index', 0)
        next_items_found = False

        for check_idx in range(current_seg_idx + 1, len(category_by_segment)):
            cat_name = category_by_segment[check_idx]
            if categories.get(cat_name):
                next_items_found = True
                break

        if next_items_found:
            state['segment_index'] = current_seg_idx + 1
            if state['segment_index'] < 3:
                state['phase'] = 'start_segment'
            else:
                state['phase'] = 'restart_delay'
                state['started'] = now
        else:
            log('%s: Buy items: No more items in remaining categories; skipping unused route segments.' % Plugin)
            state['phase'] = 'restart_delay'
            state['started'] = now

    elif phase == 'restart_delay':
        if now - state.get('started', now) >= 1.0:
            state['phase'] = 'restart_script'
            state['started'] = now

    elif phase == 'restart_script':
        pos = get_position() or {}
        char = get_character_data() or {}
        state['return_start'] = (float(char.get('x', pos.get('x', 0))),
                                 float(char.get('y', pos.get('y', 0))))
        try:
            start_script('use,returnscroll')
            state['phase'] = 'restart_wait_teleport'
            state['started'] = now
            state['last_teleport_check'] = now
            log('%s: Buy items: started returnscroll. Waiting for teleport.' % Plugin)
        except Exception as ex:
            log('%s: Buy items: returnscroll failed: %s' % (Plugin, ex))
            state['phase'] = 'restart_delay'
            state['started'] = now

    elif phase == 'restart_wait_teleport':
        if now - state.get('last_teleport_check', 0) >= 2.0:
            state['last_teleport_check'] = now
            char = get_character_data() or {}
            current = (float(char.get('x', 0)), float(char.get('y', 0)))
            original = state.get('return_start', current)

            teleported = abs(current[0] - original[0]) > 1.0 or abs(current[1] - original[1]) > 1.0
            timeout = now - state.get('started', now) >= 120.0

            if teleported or timeout:
                if timeout:
                    log('%s: Buy items: Teleport timeout reached (120s).' % Plugin)
                else:
                    log('%s: Buy items: Teleport detected.' % Plugin)
                state['phase'] = 'restart_final_wait'
                state['started'] = now

    elif phase == 'restart_final_wait':
        if now - state.get('started', now) >= 5.0:
            log('%s: Buy items: Sequence finished. Checking inventory for all bought items.' % Plugin)
            plan = state.get('plan', {})
            categories = plan.get('categories', {})
            for cat_name, items in categories.items():
                for item in items:
                    save_if_in_inventory(item, 1)
            log('%s: Buy items: Starting bot.' % Plugin)
            _ensure_bot_started('Buy items')
            buy_items_state = None

# ============================================================
# Auto Hometown Logic
# ============================================================
HOMETOWN_MAX_ATTEMPTS = 2
HOMETOWN_STOP_DELAY = 4.0
HOMETOWN_TELEPORT_DELAY = 2.0
HOMETOWN_SPAWN_DELAY = 1.0
HOMETOWN_TARGET_TOLERANCE = 3.0
HOMETOWN_RETRY_WAIT = 3.0

HOMETOWN_DEFAULTS = [
    {'enabled': False, 'race': 'Chinese', 'town': 'Jangan', 'level': 0, 'teleport': (25000, 6446, 1088, -32), 'spawn': (25000, 6433, 1099, -32)},
    {'enabled': True,  'race': 'Chinese', 'town': 'Donwhang', 'level': 28, 'teleport': (26265, 3552, 2088, -106), 'spawn': (26265, 3554, 2070, -106)},
    {'enabled': True,  'race': 'All',     'town': 'Hotan', 'level': 41, 'teleport': (23687, 113, 32, 244), 'spawn': (23687, 116, 15, 244)},
    {'enabled': True,  'race': 'Europe',  'town': 'Samarkand', 'level': 32, 'teleport': (27244, -5176, 2870, 192), 'spawn': (27244, -5157, 2830, 180)},
    {'enabled': False, 'race': 'Europe',  'town': 'Constantinople', 'level': 0, 'teleport': (26959, -10660, 2598, 83), 'spawn': (26959, -10654, 2601, 83)},
    {'enabled': False, 'race': 'All',     'town': 'Alexandria S', 'level': 101, 'teleport': (23088, -16643, -294, 863), 'spawn': (23088, -16635, -331, 863)},
    {'enabled': False, 'race': 'All',     'town': 'Alexandria N', 'level': 101, 'teleport': (23602, -16137, 61, 1525), 'spawn': (23603, -16117, 52, 1537)},
    {'enabled': False, 'race': 'All',     'town': 'Baghdad', 'level': 130, 'teleport': (22618,-8534,-718,-236), 'spawn': (22618,-8533,-736,-236)},
    {'enabled': False, 'race': 'All',     'town': 'Jangan', 'level': 0, 'teleport': (25000, 6446, 1088, -32), 'spawn': (25000, 6433, 1099, -32), 'custom_town': True},
]

hometown_rules = []
hometown_state = None
hometown_last_character = None
hometown_last_tab2_signature = None
hometown_last_check = 0.0
auto_settings_signature = None

def _hometown_copy_defaults():
    return [dict(r, teleport=tuple(r['teleport']), spawn=tuple(r['spawn'])) for r in HOMETOWN_DEFAULTS]

def _hometown_race_options():
    return ['Chinese', 'Europe', 'All']

def _hometown_town_options():
    return ['Jangan', 'Donwhang', 'Hotan', 'Samarkand', 'Constantinople', 'Alexandria S', 'Alexandria N', 'Baghdad']

def _hometown_build_tab2():
    global hometown_master_check
    x = 450
    hometown_master_check = QtBind.createCheckBox(tab2, 'hometown_master_clicked', '', x - 3, 5)
    QtBind.createLabel(tab2, '<b>Enable Auto Hometown</b>', x + 22, 10)
    QtBind.createLabel(tab2, 'Set Hometown at a given Level per Race', x + 0, 33)
    y = 55
    QtBind.createLabel(tab2, 'Enable', x + 0, y)
    QtBind.createLabel(tab2, 'Race', x + 45, y)
    QtBind.createLabel(tab2, 'Town', x + 120, y)
    QtBind.createLabel(tab2, 'At Lvl', x + 212, y)
    for i, rule in enumerate(HOMETOWN_DEFAULTS):
        yy = y + 23 + i * 27
        rule['check'] = QtBind.createCheckBox(tab2, 'hometown_enable_clicked', '', x - 3, yy - 4)
        if rule.get('custom_town'):
            rule['race_label'] = QtBind.createLabel(tab2, 'All', x + 38, yy + 2)
            rule['combo'] = QtBind.createCombobox(tab2, x + 95, yy - 3, 115, 21)
            for town_name in _hometown_town_options():
                QtBind.append(tab2, rule['combo'], town_name)
        else:
            rule['combo'] = QtBind.createCombobox(tab2, x + 30, yy - 3, 80, 21)
            for race in _hometown_race_options():
                QtBind.append(tab2, rule['combo'], race)
            QtBind.createLabel(tab2, rule['town'], x + 120, yy + 2)
        rule['level_edit'] = QtBind.createLineEdit(tab2, str(rule['level']), x + 210, yy - 3, 45, 21)

_hometown_build_tab2()

def _hometown_character_defaults():
    return {'hometown_rules': [dict(r, teleport=tuple(r['teleport']), spawn=tuple(r['spawn'])) for r in HOMETOWN_DEFAULTS]}

def _hometown_ensure_character():
    global current_character
    global hometown_rules
    char = get_character_key()
    if not char:
        return False
    current_character = char
    settings = character_settings.setdefault(char, get_default_character_settings())
    rules = settings.get('hometown_rules') if isinstance(settings, dict) else None
    if not isinstance(rules, list) or len(rules) != len(HOMETOWN_DEFAULTS) or any(not isinstance(r, dict) for r in rules):
        rules = _hometown_character_defaults()['hometown_rules']
        settings['hometown_rules'] = rules
    hometown_rules = rules
    return True

def _hometown_refresh_tab2():
    if not _hometown_ensure_character():
        return
    settings = character_settings.get(current_character, {})
    QtBind.setChecked(tab2, hometown_master_check, bool(settings.get('hometown_enabled', True)))
    for i, rule in enumerate(hometown_rules):
        base = HOMETOWN_DEFAULTS[i]
        QtBind.setChecked(tab2, base['check'], bool(rule.get('enabled', False)))
        QtBind.setText(tab2, base['level_edit'], str(int(rule.get('level', base['level']))))
        try:
            QtBind.setText(tab2, base['combo'], rule.get('town', base['town']) if base.get('custom_town') else rule.get('race', base['race']))
        except Exception:
            pass

def _hometown_read_tab2(save=True):
    global hometown_rules
    if not _hometown_ensure_character():
        return False
    changed = False
    for i, base in enumerate(HOMETOWN_DEFAULTS):
        rule = hometown_rules[i]
        enabled_now = bool(QtBind.isChecked(tab2, base['check']))
        if base.get('custom_town'):
            town_now = QtBind.text(tab2, base['combo']).strip()
            if town_now not in _hometown_town_options():
                town_now = str(rule.get('town', 'Jangan'))
            race_now = 'All'
            town_base = next((r for r in HOMETOWN_DEFAULTS if not r.get('custom_town') and r['town'] == town_now), HOMETOWN_DEFAULTS[0])
        else:
            race_now = QtBind.text(tab2, base['combo']).strip()
            if race_now not in _hometown_race_options():
                race_now = base['race']
            town_now = rule.get('town', base['town'])
            town_base = None
        try:
            level_now = int(QtBind.text(tab2, base['level_edit']).strip())
        except Exception:
            level_now = int(rule.get('level', base['level']))
        level_now = max(0, min(255, level_now))
        if (rule.get('enabled') != enabled_now or rule.get('race') != race_now or int(rule.get('level', 0)) != level_now or (base.get('custom_town') and rule.get('town') != town_now)):
            rule['enabled'] = enabled_now
            rule['race'] = race_now
            rule['level'] = level_now
            if base.get('custom_town'):
                rule['town'] = town_now
                rule['teleport'] = tuple(town_base['teleport'])
                rule['spawn'] = tuple(town_base['spawn'])
            changed = True
        QtBind.setText(tab2, base['level_edit'], str(level_now))
    if changed and save:
        character_settings[current_character]['hometown_rules'] = hometown_rules
        if not any(bool(rule.get('enabled', False)) for rule in hometown_rules):
            character_settings[current_character]['hometown_enabled'] = False
            QtBind.setChecked(tab2, hometown_master_check, False)
        save_config()
    return changed

def hometown_master_clicked(checked):
    if not _hometown_ensure_character():
        return
    character_settings[current_character]['hometown_enabled'] = bool(checked)
    save_config()
    log('%s: Auto Hometown manually %s for [%s].' % (Plugin, 'enabled' if checked else 'disabled', current_character))

def hometown_enable_clicked(checked):
    _hometown_read_tab2(save=True)

def _hometown_signature():
    sig = []
    try:
        master = bool(QtBind.isChecked(tab2, hometown_master_check))
    except Exception:
        master = True
    sig.append(('master', master))
    for base in HOMETOWN_DEFAULTS:
        try: level = QtBind.text(tab2, base['level_edit']).strip()
        except Exception: level = ''
        try: race = QtBind.text(tab2, base['combo']).strip()
        except Exception: race = ''
        try: enabled_now = bool(QtBind.isChecked(tab2, base['check']))
        except Exception: enabled_now = False
        sig.append((enabled_now, race, level))
    return tuple(sig)

def _hometown_current_region():
    try:
        p = get_position()
        return int(p.get('region', 0)) if p else 0
    except Exception:
        return 0

def _hometown_current_town():
    region = _hometown_current_region()
    for rule in HOMETOWN_DEFAULTS:
        if int(rule['spawn'][0]) == region or int(rule['teleport'][0]) == region:
            return rule['town']
    return None

def _hometown_rule_matches(rule, race, level):
    return bool(rule.get('enabled')) and int(rule.get('level', 0)) <= level and rule.get('race') in ('All', race)

def _hometown_select_rule(race, level):
    candidates = [r for r in hometown_rules if _hometown_rule_matches(r, race, level)]
    if not candidates:
        return None
    return max(candidates, key=lambda r: int(r.get('level', 0)))

def _hometown_generate_and_start(target, label):
    region, x, y, z = target
    try:
        lines = generate_script(region, x, y, z)
    except Exception as ex:
        log('%s: Auto Hometown: generate_script failed [%s]: %s' % (Plugin, label, ex))
        return False
    if not lines:
        log('%s: Auto Hometown: generate_script returned no route [%s].' % (Plugin, label))
        return False
    lines = [str(line).strip() for line in lines if str(line).strip()]
    try:
        start_script('\n'.join(lines))
    except Exception as ex:
        log('%s: Auto Hometown: start_script failed [%s]: %s' % (Plugin, label, ex))
        return False
    log('%s: Auto Hometown: Walk to [%s].' % (Plugin, label))
    return True

def _hometown_disable_through_level(level):
    changed = False
    for i, rule in enumerate(hometown_rules):
        if int(rule.get('level', 0)) <= level and rule.get('enabled'):
            rule['enabled'] = False
            changed = True
    if changed:
        character_settings[current_character]['hometown_rules'] = hometown_rules
        if not any(bool(item.get('enabled', False)) for item in hometown_rules):
            character_settings[current_character]['hometown_enabled'] = False
        _hometown_refresh_tab2()
        save_config()

def _hometown_finish(rule):
    level = int(rule.get('level', 0))
    _hometown_disable_through_level(level)

HOMETOWN_REGION_NAMES = {
    25000: 'Jangan',
    26265: 'Donwhang',
    23687: 'Hotan',
    27244: 'Samarkand',
    26959: 'Constantinople',
    23602: 'alexandria',
    23603: 'alexandria',
    23088: 'alexandria',
    22618: 'Baghdad',
}

def _hometown_find_recall_npc(rule):
    target_region = int(rule['spawn'][0])
    expected_name = HOMETOWN_REGION_NAMES.get(target_region, rule.get('town', ''))
    npcs = get_npcs() or {}
    for uid, npc in npcs.items():
        npc_name = str(npc.get('name', ''))
        if expected_name.strip().lower() in npc_name.strip().lower():
            return uid, npc_name
    return 0, expected_name

def _hometown_set_recall(rule):
    try:
        uid, npc_name = _hometown_find_recall_npc(rule)
        if not uid:
            return False
        import struct
        inject_joymax(0x7059, struct.pack('<I', int(uid)), False)
        log('%s: New Hometown [%s] is set.' % (Plugin, rule.get('town', npc_name)))
        return True
    except Exception as ex:
        log('%s: Auto Hometown: recall failed for [%s]: %s' % (Plugin, rule.get('town', '?'), ex))
        return False

def _hometown_start_change(rule):
    global hometown_state
    hometown_state = {
        'rule': rule,
        'attempt': 1,
        'phase': 'stop_wait',
        'started': time.time(),
        'target_kind': 'teleport'
    }
    log('%s: Auto Hometown: starting change to %s (attempt %d/%d).' % (Plugin, rule['town'], hometown_state['attempt'], HOMETOWN_MAX_ATTEMPTS))
    try:
        stop_bot()
    except Exception:
        pass

def _hometown_retry_or_disable():
    global hometown_state
    if not hometown_state:
        return
    rule = hometown_state['rule']
    attempt = hometown_state['attempt']
    if attempt >= HOMETOWN_MAX_ATTEMPTS:
        log('%s: Auto Hometown: %d/%d attempts failed. Rule [%s] disabled.' % (Plugin, attempt, HOMETOWN_MAX_ATTEMPTS, rule['town']))
        rule['enabled'] = False
        if not any(bool(item.get('enabled', False)) for item in hometown_rules):
            character_settings[current_character]['hometown_enabled'] = False
        _hometown_refresh_tab2()
        save_config()
        hometown_state = None
        _ensure_bot_started('Auto Hometown')
        return
    hometown_state['attempt'] = attempt + 1
    hometown_state['phase'] = 'retry_wait'
    hometown_state['started'] = time.time()
    log('%s: Auto Hometown: retrying [%s] attempt %d/%d.' % (Plugin, rule['town'], hometown_state['attempt'], HOMETOWN_MAX_ATTEMPTS))

def _auto_save_tab1_settings():
    global auto_settings_signature
    global enabled
    global solo
    global random_area
    global dont_change_back_to_lower_spots
    global members
    global levelOffset
    global BUY_GOLD_THRESHOLD
    global buy_keep_town_gold_enabled

    if loading_character_settings or not current_character:
        return
    try:
        sig = (
            bool(QtBind.isChecked(tab1, checkEnable)),
            bool(QtBind.isChecked(tab1, checkSolo)),
            bool(QtBind.isChecked(tab1, checkRandomArea)),
            bool(QtBind.isChecked(tab1, checkNoDownlevel)),
            QtBind.text(tab1, editMembers).strip(),
            QtBind.text(tab1, editLevelOffset).strip(),
            bool(QtBind.isChecked(tab1, checkXControl)),
            QtBind.text(tab1, editXControlStop),
            QtBind.text(tab1, editXControlDelay1),
            QtBind.text(tab1, editXControlSetPos),
            QtBind.text(tab1, editXControlSetRange),
            QtBind.text(tab1, editXControlDelay2),
            QtBind.text(tab1, editXControlStart),
            QtBind.text(tab2, buy_gold_threshold_edit).strip() if 'buy_gold_threshold_edit' in globals() else '0',
            bool(QtBind.isChecked(tab2, buy_keep_town_gold_check)) if 'buy_keep_town_gold_check' in globals() else False,
            spot_mode
        )
    except Exception:
        return
    if auto_settings_signature is None:
        auto_settings_signature = sig
        return
    if sig == auto_settings_signature:
        return
    auto_settings_signature = sig
    try:
        enabled = sig[0]
        solo = sig[1]
        random_area = sig[2]
        dont_change_back_to_lower_spots = sig[3]
        try:
            m_val = int(sig[4])
            members = max(1, min(8, m_val))
        except Exception:
            pass

        try:
            o_val = int(sig[5])
            levelOffset = max(-255, min(255, o_val))
        except Exception:
            pass

        read_xcontrol_tab1()
        try:
            threshold_text = QtBind.text(tab2, buy_gold_threshold_edit).strip() if 'buy_gold_threshold_edit' in globals() else '0'
            threshold_value = max(0, int(threshold_text)) if threshold_text else 0
        except Exception:
            threshold_value = 0
        BUY_GOLD_THRESHOLD = threshold_value
        if 'buy_gold_threshold_edit' in globals():
            QtBind.setText(tab2, buy_gold_threshold_edit, str(threshold_value))
        buy_keep_town_gold_enabled = sig[14]

        save_character_settings()
        save_config()
    except Exception as ex:
        log('%s: Automatic GUI save error: %s' % (Plugin, ex))

def _bot_is_running():
    try:
        data = get_character_data()
    except Exception:
        return False
    return bool(data.get('botting', False)) if isinstance(data, dict) else False

def _ensure_bot_started(context):
    if _bot_is_running():
        return True
    try:
        started = start_bot()
        if started:
            return True
        log('%s: %s: start_bot() did not confirm that the bot started.' % (Plugin, context))
    except Exception as ex:
        log('%s: %s: start_bot failed: %s' % (Plugin, context, ex))
    return False

def _hometown_loop():
    global hometown_state
    global hometown_last_check
    global hometown_last_character
    global hometown_last_tab2_signature

    char = get_character_key()
    if not char:
        return
    if char != hometown_last_character:
        hometown_last_character = char
        _hometown_ensure_character()
        _hometown_refresh_tab2()
        hometown_last_tab2_signature = _hometown_signature()
        hometown_state = None
        hometown_last_check = 0.0
        return

    sig = _hometown_signature()
    if sig != hometown_last_tab2_signature:
        master_now = bool(sig[0][1]) if sig and sig[0][0] == 'master' else True
        if master_now:
            _hometown_read_tab2(save=True)
        else:
            character_settings[current_character]['hometown_enabled'] = False
            save_config()
        hometown_last_tab2_signature = sig

    now = time.time()

    if hometown_state:
        phase = hometown_state['phase']
        rule = hometown_state['rule']

        if phase == 'retry_wait':
            if now - hometown_state['started'] >= HOMETOWN_RETRY_WAIT:
                hometown_state['phase'] = 'stop_wait'
                hometown_state['started'] = now
                try:
                    stop_bot()
                except Exception:
                    pass
            return

        if phase == 'stop_wait':
            if now - hometown_state['started'] >= HOMETOWN_STOP_DELAY:
                hometown_state['phase'] = 'route_to_destination'
                hometown_state['started'] = now
                if not _hometown_generate_and_start(rule['teleport'], 'TELEPORT %s' % rule['town']):
                    _hometown_retry_or_disable()
            return

        if phase == 'route_to_destination':
            try:
                pos = get_position() or {}
                px = float(pos.get('x', 0))
                py = float(pos.get('y', 0))
                pregion = int(pos.get('region', 0))
                target_region = int(rule['teleport'][0])
                target_x = float(rule['teleport'][1])
                target_y = float(rule['teleport'][2])
                close_xy = (abs(px - target_x) <= HOMETOWN_TARGET_TOLERANCE and
                            abs(py - target_y) <= HOMETOWN_TARGET_TOLERANCE)
                if pregion == target_region and close_xy:
                    hometown_state['phase'] = 'before_recall'
                    hometown_state['started'] = now
                    log('%s: Auto Hometown: teleport point [%s] reached. Waiting %.1fs before recall.' % (Plugin, rule['town'], HOMETOWN_TELEPORT_DELAY))
                elif now - hometown_state['started'] > 120:
                    log('%s: Auto Hometown: teleport point [%s] not reached after 120s.' % (Plugin, rule['town']))
                    _hometown_retry_or_disable()
            except Exception as ex:
                log('%s: Auto Hometown: destination position check error: %s' % (Plugin, ex))
            return

        if phase == 'before_recall':
            if now - hometown_state['started'] >= HOMETOWN_TELEPORT_DELAY:
                if _hometown_set_recall(rule):
                    hometown_state['phase'] = 'after_recall_wait'
                    hometown_state['started'] = now
                else:
                    _hometown_retry_or_disable()
            return

        if phase == 'after_recall_wait':
            if now - hometown_state['started'] >= HOMETOWN_SPAWN_DELAY:
                hometown_state['phase'] = 'route_to_spawn'
                hometown_state['started'] = now
                if not _hometown_generate_and_start(rule['spawn'], 'SPAWN %s' % rule['town']):
                    _hometown_retry_or_disable()
            return

        if phase == 'route_to_spawn':
            try:
                pos = get_position() or {}
                px = float(pos.get('x', 0))
                py = float(pos.get('y', 0))
                pregion = int(pos.get('region', 0))
                target_region = int(rule['spawn'][0])
                target_x = float(rule['spawn'][1])
                target_y = float(rule['spawn'][2])
                close_xy = (abs(px - target_x) <= HOMETOWN_TARGET_TOLERANCE and
                            abs(py - target_y) <= HOMETOWN_TARGET_TOLERANCE)
                if pregion == target_region and close_xy:
                    hometown_state['phase'] = 'before_start'
                    hometown_state['started'] = now
                    log('%s: Auto Hometown: spawn [%s] reached. Waiting %.1fs before bot start.' % (Plugin, rule['town'], HOMETOWN_SPAWN_DELAY))
                elif now - hometown_state['started'] > 120:
                    log('%s: Auto Hometown: spawn [%s] not reached after 120s.' % (Plugin, rule['town']))
                    _hometown_retry_or_disable()
            except Exception as ex:
                log('%s: Auto Hometown: spawn position check error: %s' % (Plugin, ex))
            return

        if phase == 'before_start':
            if now - hometown_state['started'] >= HOMETOWN_SPAWN_DELAY:
                _hometown_finish(rule)
                hometown_state = None
                _ensure_bot_started('Auto Hometown')
            return
        return

    settings = character_settings.get(current_character, {})
    if not bool(settings.get('hometown_enabled', True)):
        return

    try:
        char_data = get_character_data()
    except Exception:
        return
    if not isinstance(char_data, dict) or not bool(char_data.get('botting', False)):
        return

    current_region = _hometown_current_region()
    town_regions = {int(r['teleport'][0]) for r in HOMETOWN_DEFAULTS} | {int(r['spawn'][0]) for r in HOMETOWN_DEFAULTS}
    if current_region not in town_regions:
        return

    if now - hometown_last_check < 2.0:
        return
    hometown_last_check = now

    level = int(char_data.get('level', 0))
    race = get_character_race()
    if race not in ('Chinese', 'Europe'):
        return

    _hometown_ensure_character()
    rule = _hometown_select_rule(race, level)
    if not rule:
        return

    current_town = _hometown_current_town() or ('Region %d' % current_region)
    log('%s: Auto Hometown: Change town from %s to %s' % (Plugin, current_town, rule['town']))
    log('%s: Auto Hometown: Generate script from Region %d X %d Y %d Z %d to' % (Plugin, current_region, int(get_position().get('x', 0)), int(get_position().get('y', 0)), int(get_position().get('z', 0))))
    log('%s: Auto Hometown: %s Region %d X %d Y %d Z %d' % (Plugin, rule['town'], int(rule['spawn'][0]), int(rule['spawn'][1]), int(rule['spawn'][2]), int(rule['spawn'][3])))
    _hometown_start_change(rule)

# ============================================================
# Game & phBot Events
# ============================================================
def load_character_settings_when_ready():
    character = get_character_name()
    if character:
        load_character_settings()
        return
    Timer(2.0, load_character_settings_when_ready, []).start()

def joined_game():
    global area_change_pending
    global pending_area
    global area_change_stage

    cancel_area_change_timer()
    area_change_pending = False
    pending_area = None
    area_change_stage = 0
    reset_area_change_death_timer()

    log('%s: Character joined game.' % Plugin)
    Timer(1.0, load_character_settings_when_ready, []).start()

def teleported():
    global buy_items_pending
    try:
        if buy_items_state:
            log('%s: Buy items: teleport ignored; AutoBuy is already running.' % Plugin)
            return
        if buy_items_pending:
            return
        buy_items_pending = True
    except Exception as ex:
        log('%s: Buy items: teleport trigger failed: %s' % (Plugin, ex))

def handle_joymax(opcode, data):
    if enabled and opcode in (0x3054, 0x3056):
        check_party()
    return True

def handle_event(t, data):
    global area_change_pending
    global area_change_death_remaining

    if t == 4 and enabled:
        check_party()

    if t == 7 and area_change_pending and area_change_stage in (1, 2):
        area_change_death_remaining = DEATH_WAIT_TIMEOUT
        log('%s: Character died during area change. Maximum recovery wait is %d seconds.' % (Plugin, DEATH_WAIT_TIMEOUT))
        schedule_area_change(1.0)


# ============================================================
# Update Checker
# ============================================================
def check_for_update():
    global update_available, latest_online_version
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE

        url = "https://raw.githubusercontent.com/chefkoch1837/phBot/main/BetterTraining.py?t=" + str(int(time.time()))
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/User'})
        
        with urllib.request.urlopen(req, timeout=5, context=ctx) as response:
            content = response.read().decode('utf-8')
            
            match = re.search(r"PluginVersion\s*=\s*['\"]([^'\"]+)['\"]", content)
            if match:
                online_version_str = match.group(1).strip()
                
                # Helper function: parses "1.1.2 Beta" -> [1, 1, 2]
                def parse_v(v_str):
                    v_match = re.search(r'([0-9]+(?:\.[0-9]+)*)', v_str)
                    if v_match:
                        return [int(x) for x in v_match.group(1).split('.')]
                    return [0]

                online_v = parse_v(online_version_str)
                local_v = parse_v(PluginVersion)
                
                if online_v > local_v:
                    update_available = True
                    latest_online_version = online_version_str
                    msg = 'New version available: v%s > v%s' % (PluginVersion, online_version_str)
                    log('%s: %s' % (Plugin, msg))
                    log('BetterTraining: https://github.com/chefkoch1837/phBot/blob/main/BetterTraining.py')
                    
                    # Update label text in red and show 1-click update button
                    try:
                        red_msg = '<font color="red"><b>New version available: v%s &gt; v%s</b></font>' % (PluginVersion, online_version_str)
                        QtBind.setText(tab1, lbl_version, red_msg)
                        if current_view == 'main':
                            QtBind.move(tab1, btn_update_github, 564, 16)
                    except Exception as ui_ex:
                        log('%s: Could not update UI label: %s' % (Plugin, ui_ex))
                else:
                    log('%s: Plugin is up to date.' % Plugin)
            else:
                log('%s: Update Check - Could not find PluginVersion in online file.' % Plugin)
                
    except Exception as ex:
        log('%s: Update Check failed: %s' % (Plugin, str(ex)))

def _reload_spots_from_disk():
    _read_spots_file()

def _training_spot_loop():
    global last_spot_check
    global area_change_pending
    global pending_area
    global area_change_stage

    if not enabled:
        return

    now = time.time()
    if area_change_pending:
        if area_change_start_time > 0 and (now - area_change_start_time > 60.0):
            log('%s: Warning: Area change pending timed out (>60s). Resetting area change state.' % Plugin)
            area_change_pending = False
            pending_area = None
            area_change_stage = 0
            reset_area_change_death_timer()
        return

    if globals().get('buy_items_state') is not None or globals().get('hometown_state') is not None:
        return

    if now - last_spot_check < 3.0:
        return
    last_spot_check = now

    if not _bot_is_running():
        return
    if not is_character_alive():
        return

    check_party()

def event_loop():
    global buy_items_pending
    try:
        if current_view == 'spot_manager' and not sm_click_timer:
            start_sm_click_timer()
        _check_list_click()
        _auto_save_tab1_settings()
        _hometown_loop()
        _buy_items_loop()
        _training_spot_loop()
        if buy_items_pending and not hometown_state and not buy_items_state:
            buy_items_pending = False
            Timer(1.0, _buy_items_after_teleport, []).start()
    except Exception as ex:
        log('%s: BetterTraining loop error: %s' % (Plugin, ex))

# ============================================================
# Spot Manager Native Logic (100% QtBind)
# ============================================================
sm_all_mobs = []
sm_filtered_mobs = []
sm_loaded_db_path = None
sm_last_mob_idx = -1
sm_last_global_idx = -1
sm_last_server_idx = -1
sm_is_updating_list = False
sm_click_timer = None

def _sm_click_loop():
    global sm_click_timer
    sm_click_timer = None
    if current_view != 'spot_manager':
        return
    try:
        _check_list_click()
    except Exception:
        pass
    if current_view == 'spot_manager':
        try:
            sm_click_timer = Timer(0.2, _sm_click_loop)
            sm_click_timer.daemon = True
            sm_click_timer.start()
        except Exception:
            pass

def start_sm_click_timer():
    global sm_click_timer
    stop_sm_click_timer()
    if current_view == 'spot_manager':
        try:
            sm_click_timer = Timer(0.2, _sm_click_loop)
            sm_click_timer.daemon = True
            sm_click_timer.start()
        except Exception:
            pass

def stop_sm_click_timer():
    global sm_click_timer
    if sm_click_timer:
        try:
            sm_click_timer.cancel()
        except Exception:
            pass
        sm_click_timer = None

def _check_list_click():
    global sm_last_mob_idx, sm_last_global_idx, sm_last_server_idx, sm_is_updating_list
    if sm_is_updating_list or current_view != 'spot_manager':
        return

    # 1. Global Spots click
    g_idx = QtBind.currentIndex(tab1, sm_global_list)
    if g_idx != -1 and g_idx != sm_last_global_idx:
        sm_last_global_idx = g_idx
        g_spots = spots_by_section.get('Spots', [])
        if 0 <= g_idx < len(g_spots):
            sm_is_updating_list = True
            try:
                g_spots[g_idx]['checked'] = not g_spots[g_idx].get('checked', False)
                sm_refresh_spots('global')
            finally:
                sm_is_updating_list = False
                sm_last_global_idx = -1
        return

    # 2. Server Spots click
    s_idx = QtBind.currentIndex(tab1, sm_server_list)
    if s_idx != -1 and s_idx != sm_last_server_idx:
        sm_last_server_idx = s_idx
        sec = get_server_spot_section()
        s_spots = spots_by_section.get(sec, [])
        if 0 <= s_idx < len(s_spots):
            sm_is_updating_list = True
            try:
                s_spots[s_idx]['checked'] = not s_spots[s_idx].get('checked', False)
                sm_refresh_spots('server')
            finally:
                sm_is_updating_list = False
                sm_last_server_idx = -1
        return

    # 3. Mob List click
    mob_idx = QtBind.currentIndex(tab1, sm_mob_list)
    if mob_idx != -1 and mob_idx != sm_last_mob_idx:
        sm_last_mob_idx = mob_idx
        if 0 <= mob_idx < len(sm_filtered_mobs):
            sm_is_updating_list = True
            try:
                sm_filtered_mobs[mob_idx]['checked'] = not sm_filtered_mobs[mob_idx].get('checked', False)
                sm_refresh_mob_list_ui()
            finally:
                sm_is_updating_list = False
                sm_last_mob_idx = -1
        return

def get_server_spot_section():
    try:
        db_file = get_server_db_filename()
        if db_file:
            return 'Spots_' + db_file
        server = get_server_name()
        if server and server != 'UnknownServer':
            return 'Spots_' + server + '.db3'
    except Exception:
        pass
    return 'Spots_server.db3'

def _query_server_mobs(db_path):
    if not db_path or not os.path.exists(db_path):
        return []
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        try:
            conn.create_function("floor", 1, lambda val: int(math.floor(float(val))) if val is not None else 0)
        except Exception:
            pass

        sql = """
        SELECT a.level, a.name, a.hp, b.region,
            floor(((b.region & 255) - 135) * 192 + (b.x / 10)) AS X,
            floor(((b.region / 256) - 92) * 192 + (b.y / 10)) AS Y,
            floor(b.z / 10 + 1) AS Z
        FROM monsters a
        JOIN npcpos b ON a.id = b.id
        LEFT JOIN zones c ON b.region = c.id
        WHERE a.servername LIKE 'MOB_%'
          AND a.servername NOT LIKE 'MOB_QT_%'
          AND a.rarity = 0
        ORDER BY a.level, a.hp, a.servername
        """
        try:
            rows = conn.execute(sql).fetchall()
        except Exception:
            sql_fallback = """
            SELECT a.level, a.name, a.hp, b.region,
                floor(((b.region & 255) - 135) * 192 + (b.x / 10)) AS X,
                floor(((b.region / 256) - 92) * 192 + (b.y / 10)) AS Y,
                floor(b.z / 10 + 1) AS Z
            FROM monsters a
            JOIN npcpos b ON a.id = b.id
            WHERE a.servername LIKE 'MOB_%'
              AND a.servername NOT LIKE 'MOB_QT_%'
              AND a.rarity = 0
            ORDER BY a.level, a.hp, a.servername
            """
            rows = conn.execute(sql_fallback).fetchall()
        conn.close()
        return rows
    except Exception as ex:
        try:
            log('%s: Error querying monsters: %s' % (Plugin, ex))
        except Exception:
            pass
        return []

def sm_load_db_mobs(force=False):
    global sm_all_mobs, sm_loaded_db_path
    db_path = find_client_db3_path()
    if not db_path:
        for d in _get_candidate_data_dirs():
            if os.path.exists(d):
                for f in glob.glob(os.path.join(d, '*.db3')):
                    if not os.path.basename(f).lower().startswith('login'):
                        db_path = f
                        break
            if db_path:
                break
    if not db_path or not os.path.exists(db_path):
        QtBind.setText(tab1, sm_lbl_status, 'No database found!')
        QtBind.setText(tab1, sm_lbl_db, 'DB: Not found')
        return

    if sm_all_mobs and sm_loaded_db_path == db_path and not force:
        sm_filter_mobs()
        return

    sm_loaded_db_path = db_path
    QtBind.setText(tab1, sm_lbl_db, 'DB: ' + os.path.basename(db_path))
    rows = _query_server_mobs(db_path)
    sm_all_mobs = []
    for r in rows:
        sm_all_mobs.append({
            'level': int(r['level'] or 1),
            'name': str(r['name'] or 'Unnamed'),
            'hp': int(r['hp'] or 0),
            'r': int(r['region'] or 0),
            'x': int(r['X'] or 0),
            'y': int(r['Y'] or 0),
            'z': int(r['Z'] or 0)
        })
    sm_filter_mobs()

def sm_refresh_mob_list_ui():
    QtBind.clear(tab1, sm_mob_list)
    for m in sm_filtered_mobs:
        box = '[x] ' if m.get('checked') else '[ ] '
        line = box + 'Lv.%d %s %dHP %d,%d,%d,%d' % (
            m['level'],
            m['name'][:10],
            m['hp'],
            m['r'],
            m['x'],
            m['y'],
            m['z']
        )
        QtBind.append(tab1, sm_mob_list, line)

    selected_count = sum(1 for m in sm_all_mobs if m.get('checked'))
    QtBind.setText(tab1, sm_lbl_mob_count, '%d selected, %d shown (%d total)' % (selected_count, len(sm_filtered_mobs), len(sm_all_mobs)))

def sm_filter_mobs():
    global sm_filtered_mobs
    search_txt = QtBind.text(tab1, sm_edit_search).strip().lower()
    try:
        min_lv = int(QtBind.text(tab1, sm_edit_min_lv).strip())
    except Exception:
        min_lv = 0
    try:
        max_lv = int(QtBind.text(tab1, sm_edit_max_lv).strip())
    except Exception:
        max_lv = 999

    sm_filtered_mobs = []
    for m in sm_all_mobs:
        if not (min_lv <= m['level'] <= max_lv):
            continue
        if search_txt and search_txt not in m['name'].lower() and search_txt not in str(m['level']):
            continue
        sm_filtered_mobs.append(m)

    sm_refresh_mob_list_ui()

def sm_btn_filter_clicked():
    sm_filter_mobs()

def sm_btn_reset_clicked():
    QtBind.setText(tab1, sm_edit_search, '')
    QtBind.setText(tab1, sm_edit_min_lv, '1')
    QtBind.setText(tab1, sm_edit_max_lv, '140')
    sm_filter_mobs()

def sm_btn_unselect_all_clicked():
    for m in sm_all_mobs:
        m['checked'] = False
    for m in sm_filtered_mobs:
        m['checked'] = False
    sm_refresh_mob_list_ui()
    QtBind.setText(tab1, sm_lbl_status, 'Unselected all mobs!')

def sm_refresh_spots(which='all'):
    sec = get_server_spot_section()
    g_spots = spots_by_section.get('Spots', [])
    s_spots = spots_by_section.get(sec, [])

    if which in ('all', 'global'):
        QtBind.clear(tab1, sm_global_list)
        for s in g_spots:
            box = '[x] ' if s.get('checked') else ''
            line = box + 'Lv.%s %s [%s,%s,%s,%s] Range %s %s' % (
                s.get('level', 1),
                str(s.get('name', 'Unnamed'))[:10],
                s.get('r', 0),
                s.get('x', 0),
                s.get('y', 0),
                s.get('z', 0),
                s.get('radius', 75),
                s.get('race', 'All')
            )
            QtBind.append(tab1, sm_global_list, line)

    if which in ('all', 'server'):
        QtBind.clear(tab1, sm_server_list)
        for s in s_spots:
            box = '[x] ' if s.get('checked') else ''
            line = box + 'Lv.%s %s [%s,%s,%s,%s] Range %s %s' % (
                s.get('level', 1),
                str(s.get('name', 'Unnamed'))[:10],
                s.get('r', 0),
                s.get('x', 0),
                s.get('y', 0),
                s.get('z', 0),
                s.get('radius', 75),
                s.get('race', 'All')
            )
            QtBind.append(tab1, sm_server_list, line)

    QtBind.setText(tab1, sm_lbl_spots_count, 'Global: %d spots | Server: %d spots' % (len(g_spots), len(s_spots)))

def sm_btn_all_global_clicked():
    g_spots = spots_by_section.get('Spots', [])
    if not g_spots:
        return
    any_unchecked = any(not s.get('checked') for s in g_spots)
    for s in g_spots:
        s['checked'] = any_unchecked
    sm_refresh_spots('global')

def sm_btn_all_server_clicked():
    sec = get_server_spot_section()
    s_spots = spots_by_section.get(sec, [])
    if not s_spots:
        return
    any_unchecked = any(not s.get('checked') for s in s_spots)
    for s in s_spots:
        s['checked'] = any_unchecked
    sm_refresh_spots('server')

def sm_btn_add_global_clicked():
    race_val = QtBind.text(tab1, sm_combo_race) or 'All'
    try:
        radius_val = int(QtBind.text(tab1, sm_edit_range).strip())
    except Exception:
        radius_val = 75

    checked_mobs = [m for m in sm_all_mobs if m.get('checked')]
    if not checked_mobs:
        idx = QtBind.currentIndex(tab1, sm_mob_list)
        if 0 <= idx < len(sm_filtered_mobs):
            checked_mobs = [sm_filtered_mobs[idx]]

    if not checked_mobs:
        QtBind.setText(tab1, sm_lbl_status, 'Select a mob first!')
        return

    g_spots = spots_by_section.setdefault('Spots', [])
    added = 0
    for m in checked_mobs:
        if not any(s['r'] == m['r'] and s['x'] == m['x'] and s['y'] == m['y'] and s['level'] == m['level'] for s in g_spots):
            g_spots.append({
                'race': race_val,
                'level': m['level'],
                'name': m['name'],
                'r': m['r'],
                'x': m['x'],
                'y': m['y'],
                'z': m['z'],
                'radius': radius_val
            })
            added += 1
        m['checked'] = False

    sm_refresh_mob_list_ui()
    if added > 0:
        g_spots.sort(key=lambda s: (s['level'], s['race']))
        save_spots_file()
        update_active_spots()
        sm_refresh_spots('global')
        QtBind.setText(tab1, sm_lbl_status, 'Added %d to Global!' % added)
        log('%s: Spot Manager - Added %d spot(s) to Global Spots' % (Plugin, added))
    else:
        QtBind.setText(tab1, sm_lbl_status, 'Spots already in Global!')

def sm_btn_add_server_clicked():
    race_val = QtBind.text(tab1, sm_combo_race) or 'All'
    try:
        radius_val = int(QtBind.text(tab1, sm_edit_range).strip())
    except Exception:
        radius_val = 75

    checked_mobs = [m for m in sm_all_mobs if m.get('checked')]
    if not checked_mobs:
        idx = QtBind.currentIndex(tab1, sm_mob_list)
        if 0 <= idx < len(sm_filtered_mobs):
            checked_mobs = [sm_filtered_mobs[idx]]

    if not checked_mobs:
        QtBind.setText(tab1, sm_lbl_status, 'Select a mob first!')
        return

    sec = get_server_spot_section()
    s_spots = spots_by_section.setdefault(sec, [])
    added = 0
    for m in checked_mobs:
        if not any(s['r'] == m['r'] and s['x'] == m['x'] and s['y'] == m['y'] and s['level'] == m['level'] for s in s_spots):
            s_spots.append({
                'race': race_val,
                'level': m['level'],
                'name': m['name'],
                'r': m['r'],
                'x': m['x'],
                'y': m['y'],
                'z': m['z'],
                'radius': radius_val
            })
            added += 1
        m['checked'] = False

    sm_refresh_mob_list_ui()
    if added > 0:
        s_spots.sort(key=lambda s: (s['level'], s['race']))
        save_spots_file()
        update_active_spots()
        sm_refresh_spots('server')
        QtBind.setText(tab1, sm_lbl_status, 'Added %d to Server!' % added)
        log('%s: Spot Manager - Added %d spot(s) to [%s]' % (Plugin, added, sec))
    else:
        QtBind.setText(tab1, sm_lbl_status, 'Spots already in Server!')

def sm_btn_rem_selected_clicked():
    g_spots = spots_by_section.get('Spots', [])
    sec = get_server_spot_section()
    s_spots = spots_by_section.get(sec, [])

    g_indices = [i for i, s in enumerate(g_spots) if s.get('checked')]
    s_indices = [i for i, s in enumerate(s_spots) if s.get('checked')]

    if not g_indices and not s_indices:
        g_idx = QtBind.currentIndex(tab1, sm_global_list)
        if 0 <= g_idx < len(g_spots):
            g_indices = [g_idx]
        s_idx = QtBind.currentIndex(tab1, sm_server_list)
        if 0 <= s_idx < len(s_spots):
            s_indices = [s_idx]

    total_removed = len(g_indices) + len(s_indices)
    if total_removed == 0:
        QtBind.setText(tab1, sm_lbl_status, 'No spot selected!')
        return

    which_refresh = 'all'
    if g_indices and not s_indices:
        which_refresh = 'global'
    elif s_indices and not g_indices:
        which_refresh = 'server'

    for i in sorted(g_indices, reverse=True):
        g_spots.pop(i)

    for i in sorted(s_indices, reverse=True):
        s_spots.pop(i)

    save_spots_file()
    update_active_spots()
    sm_refresh_spots(which_refresh)

    parts = []
    if g_indices:
        parts.append('%d Global' % len(g_indices))
    if s_indices:
        parts.append('%d Server' % len(s_indices))
    msg = 'Removed %s spot(s)!' % ' & '.join(parts)
    QtBind.setText(tab1, sm_lbl_status, msg)
    log('%s: Spot Manager - %s' % (Plugin, msg))

def sm_btn_view_map_clicked():
    m_checked = [m for m in sm_all_mobs if m.get('checked')]
    if m_checked:
        m = m_checked[0]
        open_spot_in_map(m.get('x', 0), m.get('y', 0), m.get('z', 0), m.get('r', 0), m.get('name', 'Mob'))
        QtBind.setText(tab1, sm_lbl_status, 'Opened map for: %s' % m.get('name', 'Mob'))
        return

    g_spots = spots_by_section.get('Spots', [])
    g_checked = [s for s in g_spots if s.get('checked')]
    if g_checked:
        s = g_checked[0]
        open_spot_in_map(s.get('x', 0), s.get('y', 0), s.get('z', 0), s.get('r', 0), s.get('name', 'Global Spot'))
        QtBind.setText(tab1, sm_lbl_status, 'Opened map for: %s' % s.get('name', 'Global Spot'))
        return

    sec = get_server_spot_section()
    s_spots = spots_by_section.get(sec, [])
    s_checked = [s for s in s_spots if s.get('checked')]
    if s_checked:
        s = s_checked[0]
        open_spot_in_map(s.get('x', 0), s.get('y', 0), s.get('z', 0), s.get('r', 0), s.get('name', 'Server Spot'))
        QtBind.setText(tab1, sm_lbl_status, 'Opened map for: %s' % s.get('name', 'Server Spot'))
        return

    m_idx = QtBind.currentIndex(tab1, sm_mob_list)
    if 0 <= m_idx < len(sm_filtered_mobs):
        m = sm_filtered_mobs[m_idx]
        open_spot_in_map(m.get('x', 0), m.get('y', 0), m.get('z', 0), m.get('r', 0), m.get('name', 'Mob'))
        QtBind.setText(tab1, sm_lbl_status, 'Opened map for: %s' % m.get('name', 'Mob'))
        return

    g_idx = QtBind.currentIndex(tab1, sm_global_list)
    if 0 <= g_idx < len(g_spots):
        s = g_spots[g_idx]
        open_spot_in_map(s.get('x', 0), s.get('y', 0), s.get('z', 0), s.get('r', 0), s.get('name', 'Global Spot'))
        QtBind.setText(tab1, sm_lbl_status, 'Opened map for: %s' % s.get('name', 'Global Spot'))
        return

    s_idx = QtBind.currentIndex(tab1, sm_server_list)
    if 0 <= s_idx < len(s_spots):
        s = s_spots[s_idx]
        open_spot_in_map(s.get('x', 0), s.get('y', 0), s.get('z', 0), s.get('r', 0), s.get('name', 'Server Spot'))
        QtBind.setText(tab1, sm_lbl_status, 'Opened map for: %s' % s.get('name', 'Server Spot'))
        return

    pos = get_position()
    if pos:
        open_spot_in_map(pos['x'], pos['y'], pos['z'], pos['region'], 'Current Position')
        QtBind.setText(tab1, sm_lbl_status, 'Opened map: Current Position')
    else:
        QtBind.setText(tab1, sm_lbl_status, 'Select a mob or spot first!')

# ============================================================
# Startup
# ============================================================
load_config()
Timer(2.0, load_character_settings_when_ready, []).start()
Timer(5.0, check_for_update, []).start()

log('Plugin: %s by Chefkoch, Inspired by Bine11 AutoTraining' % Plugin)
log('Plugin: %s v%s successfully loaded!' % (Plugin, PluginVersion))
