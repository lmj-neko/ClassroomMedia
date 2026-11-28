# web/app.py — Flask 应用工厂 + 全部路由
import base64
import datetime
import io
import os
import socket
import tempfile
import zipfile

from flask import Flask, jsonify, redirect, render_template, request, send_file, session

from core import auth, duty, notices, schedule
from core.jsonstore import read_json, update_json, write_json
from core.msgbus import post_dev_message
from core.paths import data_root, static_dir, template_dir

DAY_KEYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']

VOICES_ZH = [
    ('zh-CN-XiaoxiaoNeural', '晓晓', '女'),
    ('zh-CN-XiaoyiNeural', '晓伊', '女'),
    ('zh-CN-liaoning-XiaobeiNeural', '晓北（东北）', '女'),
    ('zh-CN-shaanxi-XiaoniNeural', '晓妮（陕西）', '女'),
    ('zh-CN-YunxiNeural', '云希', '男'),
    ('zh-CN-YunjianNeural', '云健', '男'),
    ('zh-CN-YunyangNeural', '云扬', '男'),
    ('zh-CN-YunxiaNeural', '云夏', '男'),
    ('zh-CN-YunlongNeural', '云龙', '男'),
    ('zh-HK-HiuGaaiNeural', '曉佳（粤语）', '女'),
    ('zh-HK-HiuMaanNeural', '曉曼（粤语）', '女'),
    ('zh-HK-WanLungNeural', '雲龍（粤语）', '男'),
    ('zh-TW-HsiaoChenNeural', '曉臻（台湾）', '女'),
    ('zh-TW-HsiaoYuNeural', '曉雨（台湾）', '女'),
    ('zh-TW-YunJheNeural', '雲哲（台湾）', '男'),
]

DEFAULT_QUOTES = [
    "天行健，君子以自强不息。——《周易》",
    "志不强者智不达。——《墨子》",
    "学如逆水行舟，不进则退。——《增广贤文》",
    "业精于勤，荒于嬉；行成于思，毁于随。——韩愈",
    "路漫漫其修远兮，吾将上下而求索。——屈原",
    "宝剑锋从磨砺出，梅花香自苦寒来。——《警世贤文》",
    "不积跬步，无以至千里；不积小流，无以成江海。——荀子",
    "读书破万卷，下笔如有神。——杜甫",
    "纸上得来终觉浅，绝知此事要躬行。——陆游",
    "莫等闲，白了少年头，空悲切。——岳飞",
    "千里之行，始于足下。——老子",
    "温故而知新，可以为师矣。——孔子",
    "非淡泊无以明志，非宁静无以致远。——诸葛亮",
    "长风破浪会有时，直挂云帆济沧海。——李白",
    "黑发不知勤学早，白首方悔读书迟。——颜真卿",
    "少年易老学难成，一寸光阴不可轻。——朱熹",
    "博观而约取，厚积而薄发。——苏轼",
    "问渠那得清如许？为有源头活水来。——朱熹",
    "世上无难事，只怕有心人。——《谚语》",
    "聪明出于勤奋，天才在于积累。——华罗庚"
]

def _lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))
        return s.getsockname()[0]
    except OSError:
        return '127.0.0.1'
    finally:
        s.close()


def _qr_b64(url):
    try:
        import qrcode
        img = qrcode.make(url)
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        return base64.b64encode(buf.getvalue()).decode()
    except Exception:
        return ''


def _ensure_defaults():
    cfg = read_json('config.json') or {}
    defaults = {
        'admin_key': '123456abc',
        'duty_template': '请 {dorm} 寝室的同学今天值日',
        'pre_minutes': 3,
        'bar_alpha': 0.55,
        'bar_bright': True,
        'bar_corner_side': 'right',
        'cue_mode': 'wav',
        'cue_wav': '',
        'voice': 'zh-CN-XiaoxiaoNeural',
        'urgent_voice': 'zh-CN-YunjianNeural',
        'tts_rate': '-5%',
        'duty_bell': '06:45',
        'web_port': 8000,
        'broadcast_next': True,
        'broadcast_duty': True,
        'weather_api_key': '',
        'weather_city': '101010100',
    }
    changed = False
    for k, v in defaults.items():
        if k not in cfg:
            cfg[k] = v
            changed = True
    if changed:
        write_json('config.json', cfg)

    sc = read_json('schedule.json') or {}
    if 'days' not in sc:
        sc = {'enabled': True, 'days': {d: [] for d in DAY_KEYS}}
        write_json('schedule.json', sc)
    else:
        for d in DAY_KEYS:
            sc['days'].setdefault(d, [])
        write_json('schedule.json', sc)

    # 初始化名言文件（如果不存在或为空）
    quotes_file = os.path.join(data_root(), "quotes.json")
    need_write = True
    if os.path.exists(quotes_file):
        try:
            import json as _json
            with open(quotes_file, "r", encoding="utf-8") as f:
                existing = _json.load(f)
            if isinstance(existing, list) and len(existing) > 0:
                need_write = False
        except Exception:
            pass
    if need_write:
        try:
            import json as _json
            with open(quotes_file, "w", encoding="utf-8") as f:
                _json.dump(DEFAULT_QUOTES, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


def create_app():
    _ensure_defaults()
    app = Flask(__name__, template_folder=template_dir(), static_folder=static_dir())
    app.secret_key = auth.secret_token()

    def _admin():
        return session.get('admin') is True

    @app.route('/')
    def index():
        return redirect('/console' if _admin() else '/login')

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if _admin():
            return redirect('/console')
        error = None
        error_mode = None
        if request.method == 'POST':
            user = request.form.get('answer', '')
            mode = request.form.get('mode', 'dynamic')
            if mode == 'dynamic' and auth.check_dynamic(user):
                session['admin'] = True
                return redirect('/console')
            if mode == 'normal' and auth.check_normal(user):
                session['admin'] = True
                return redirect('/console')
            error = '密钥不正确，请重试'
            error_mode = 'dynamic' if mode == 'dynamic' else 'normal'
        ch = auth.challenge_public()
        ip = _lan_ip()
        port = int(read_json('config.json').get('web_port', 8000))
        url = f'http://{ip}:{port}/'
        return render_template('login.html', ch=ch, qr=_qr_b64(url),
                               url=url, error=error, error_mode=error_mode)

    @app.route('/logout')
    def logout():
        session.clear()
        return redirect('/login')

    @app.route('/console')
    def console():
        if not _admin():
            return redirect('/login')
        return render_template('console.html')

    @app.route('/api/state')
    def api_state():
        if not _admin():
            return jsonify({'error': 'unauthorized'}), 401
        now = datetime.datetime.now()
        cfg = read_json('config.json')
        cur = schedule.current_period(now)
        nxt = schedule.next_period(now)

        def _slice(p):
            return None if not p else {
                'no': p.get('no'),
                'course': p.get('course', ''),
                'teacher': p.get('teacher', ''),
                'start': p.get('start'),
                'end': p.get('end'),
                'type': p.get('type', 'class'),
            }

        return jsonify({
            'now': now.strftime('%H:%M'),
            'school': cfg.get('school_name', ''),
            'current': _slice(cur),
            'next': _slice(nxt),
            'state': schedule.state_key(now),
            'duty': duty.display_text(),
            'ip': _lan_ip(),
            'port': int(cfg.get('web_port', 8000)),
        })

    @app.route('/api/schedule', methods=['GET', 'POST'])
    def api_schedule():
        if not _admin():
            return jsonify({'error': 'unauthorized'}), 401
        if request.method == 'GET':
            return jsonify(read_json('schedule.json'))
        body = request.get_json(force=True, silent=True) or {}
        days_in = body.get('days')
        if not isinstance(days_in, dict):
            return jsonify({'error': 'days 必须为对象'}), 400
        clean_days = {}
        for d in DAY_KEYS:
            raw = days_in.get(d) or []
            clean_list = []
            if isinstance(raw, list):
                for p in raw:
                    if not (p.get('no') and p.get('start') and p.get('end')):
                        continue
                    clean_list.append({
                        'no': str(p['no'])[:12],
                        'course': str(p.get('course', ''))[:24],
                        'teacher': str(p.get('teacher', ''))[:16],
                        'start': str(p['start'])[:5],
                        'end': str(p['end'])[:5],
                        'type': 'selfstudy' if p.get('type') == 'selfstudy' else 'class',
                    })
            clean_days[d] = clean_list
        write_json('schedule.json', {
            'enabled': bool(body.get('enabled', True)),
            'days': clean_days,
        })
        return jsonify({'ok': True})

    @app.route('/api/duty', methods=['GET', 'POST'])
    def api_duty():
        if not _admin():
            return jsonify({'error': 'unauthorized'}), 401
        if request.method == 'GET':
            return jsonify(read_json('duty.json'))
        body = request.get_json(force=True, silent=True) or {}
        act = body.get('action')
        try:
            if act == 'skip':
                duty.skip_today()
            elif act == 'calibrate':
                duty.calibrate(str(body.get('dorm', '')).strip())
            elif act == 'personal':
                duty.set_personal(str(body.get('text', '')).strip())
            elif act == 'clear_personal':
                duty.clear_personal()
            elif act == 'set_order':
                duty.set_order(body.get('order') or [])
            else:
                return jsonify({'error': '未知操作'}), 400
        except Exception as e:
            return jsonify({'error': f'操作失败：{e}'}), 500
        return jsonify({'ok': True, 'display': duty.display_text()})

    @app.route('/api/notices', methods=['GET', 'POST'])
    def api_notices():
        if not _admin():
            return jsonify({'error': 'unauthorized'}), 401
        if request.method == 'GET':
            return jsonify({'notices': notices.list_notices()})
        body = request.get_json(force=True, silent=True) or {}
        text = str(body.get('text', '')).strip()
        level = str(body.get('level', 'normal'))
        if not text or level not in notices.LEVELS:
            return jsonify({'error': '文本与级别不能为空/非法'}), 400
        if level in ('strong', 'urgent') and schedule.is_in_class():
            p = schedule.current_period() or {}
            return jsonify({
                'error': f'当前正在上{p.get("course") or p.get("no", "课")}，较强/紧急通知请课间再发',
                'blocked': True,
            }), 403
        dur = body.get('duration_min') or body.get('duration') or 30
        n = notices.add_notice(
            text, level, int(dur),
            body.get('scheduled_at') or None,
            repeat=body.get('repeat', 1),
        )
        return jsonify({'ok': True, 'notice': n})

    @app.route('/api/notices/<nid>', methods=['DELETE'])
    def api_notice_del(nid):
        if not _admin():
            return jsonify({'error': 'unauthorized'}), 401
        return jsonify({'ok': notices.cancel_notice(nid)})

    @app.route('/api/config', methods=['GET', 'POST'])
    def api_config():
        if not _admin():
            return jsonify({'error': 'unauthorized'}), 401
        if request.method == 'GET':
            cfg = dict(read_json('config.json'))
            cfg.pop('admin_key', None)
            return jsonify(cfg)
        body = request.get_json(force=True, silent=True) or {}
        allow = ('school_name', 'voice', 'urgent_voice',
                 'tts_rate', 'tts_pitch', 'tts_volume',
                 'cue_mode', 'cue_wav', 'broadcast_next', 'broadcast_duty',
                 'duty_bell', 'duty_template', 'pre_minutes',
                 'bar_alpha', 'bar_bright', 'web_port',
                 'weather_api_key', 'weather_city')
        patch = {k: v for k, v in body.items() if k in allow}
        if 'bar_alpha' in patch:
            try:
                patch['bar_alpha'] = max(0.5, min(1.0, float(patch['bar_alpha'])))
            except (TypeError, ValueError):
                patch.pop('bar_alpha')
        if 'pre_minutes' in patch:
            try:
                patch['pre_minutes'] = max(0, min(30, int(patch['pre_minutes'])))
            except (TypeError, ValueError):
                patch.pop('pre_minutes')
        update_json('config.json', patch)
        return jsonify({'ok': True})

    @app.route('/api/auth/change_password', methods=['POST'])
    def api_change_password():
        if not _admin():
            return jsonify({'error': 'unauthorized'}), 401
        body = request.get_json(force=True, silent=True) or {}
        if not auth.check_normal(str(body.get('old', ''))):
            return jsonify({'error': '当前普通密钥不正确'}), 400
        new = str(body.get('new', ''))
        if len(new) < 6:
            return jsonify({'error': '新密钥至少 6 位'}), 400
        update_json('config.json', {'admin_key': new})
        return jsonify({'ok': True})

    @app.route('/api/voice/list')
    def api_voice_list():
        return jsonify({
            'voices': [{'id': i, 'name': n, 'gender': g} for i, n, g in VOICES_ZH]
        })

    @app.route('/api/upload/wav', methods=['POST'])
    def api_upload_wav():
        if not _admin():
            return jsonify({'error': 'unauthorized'}), 401
        f = request.files.get('file')
        if not f or not f.filename:
            return jsonify({'error': '未收到文件'}), 400
        if not f.filename.lower().endswith('.wav'):
            return jsonify({'error': '仅支持 .wav 文件'}), 400
        dst = os.path.join(data_root(), 'cue.wav')
        try:
            f.save(dst)
        except OSError as e:
            return jsonify({'error': f'保存失败：{e}'}), 500
        update_json('config.json', {'cue_mode': 'wav', 'cue_wav': dst})
        return jsonify({'ok': True, 'name': 'cue.wav', 'path': dst})

    @app.route('/api/devmsg', methods=['POST'])
    def api_devmsg():
        if not _admin():
            return jsonify({'error': 'unauthorized'}), 401
        body = request.get_json(force=True, silent=True) or {}
        text = str(body.get('text', '')).strip()
        if not text:
            return jsonify({'error': '文本为空'}), 400
        try:
            secs = int(body.get('seconds', 15))
        except (TypeError, ValueError):
            secs = 15
        post_dev_message(text, max(3, min(3600, secs)), bool(body.get('speak')))
        return jsonify({'ok': True})

    @app.route('/api/challenge')
    def api_challenge():
        return jsonify(auth.challenge_public())

    # ================= 名言管理 API =================
    @app.route('/api/quotes', methods=['GET', 'POST'])
    def api_quotes():
        if not _admin():
            return jsonify({'error': 'unauthorized'}), 401
        
        quotes_file = os.path.join(data_root(), "quotes.json")
        if request.method == 'GET':
            quotes = []
            try:
                with open(quotes_file, "r", encoding="utf-8") as f:
                    quotes = json.load(f)
            except Exception:
                pass
            
            # 如果文件不存在、为空或格式错误，返回默认名言
            if not quotes or not isinstance(quotes, list):
                quotes = DEFAULT_QUOTES
                
            return jsonify({'quotes': quotes})
            
        body = request.get_json(force=True, silent=True) or {}
        new_quotes = body.get('quotes', [])
        if not isinstance(new_quotes, list):
            return jsonify({'error': '格式错误'}), 400
            
        try:
            with open(quotes_file, "w", encoding="utf-8") as f:
                json.dump(new_quotes, f, ensure_ascii=False, indent=2)
            from core.extras import _quote_cache
            _quote_cache["date"] = "" # 清除缓存（已废弃，但保留防止报错）
            return jsonify({'ok': True})
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    # ================= 数据备份恢复 API =================
    @app.route('/api/backup/export')
    def api_backup_export():
        if not _admin():
            return jsonify({'error': 'unauthorized'}), 401
            
        data_dir = data_root()
        temp_zip = os.path.join(tempfile.gettempdir(), "ClassroomMedia_Backup.zip")
        
        with zipfile.ZipFile(temp_zip, 'w', zipfile.ZIP_DEFLATED) as zf:
            for name in ('config.json', 'schedule.json', 'duty.json', 'notices.json', 'state.json', 'quotes.json'):
                p = os.path.join(data_dir, name)
                if os.path.exists(p):
                    zf.write(p, arcname=name)
                    
        return send_file(temp_zip, as_attachment=True, download_name="ClassroomMedia_Backup.zip")

    @app.route('/api/backup/import', methods=['POST'])
    def api_backup_import():
        if not _admin():
            return jsonify({'error': 'unauthorized'}), 401
            
        f = request.files.get('file')
        if not f or not f.filename.endswith('.zip'):
            return jsonify({'error': '请上传 .zip 文件'}), 400
            
        data_dir = data_root()
        temp_zip = os.path.join(tempfile.gettempdir(), "ClassroomMedia_Restore.zip")
        f.save(temp_zip)
        
        try:
            with zipfile.ZipFile(temp_zip, 'r') as zf:
                for member in zf.namelist():
                    if '..' in member or member.startswith('/'):
                        return jsonify({'error': '压缩包内容不合法'}), 400
                zf.extractall(data_dir)
            return jsonify({'ok': True})
        except Exception as e:
            return jsonify({'error': f'解压失败: {e}'}), 500
        finally:
            if os.path.exists(temp_zip):
                os.remove(temp_zip)

    return app


def run_server():
    cfg = read_json('config.json')
    port = int(cfg.get('web_port', 8000))
    app = create_app()
    app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False, threaded=True)