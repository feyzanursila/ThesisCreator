"""Server-rendered Tezlerim pages and owner-scoped actions."""

from datetime import datetime
from email import policy
from email.parser import BytesParser
from html import escape
from http.cookies import SimpleCookie, CookieError
import json
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs

from . import archive, ethics
from .library import Conflict, Missing, pack, summary, unpack


STATUS = {"active": "Etkin", "archived": "Arşiv", "trashed": "Çöp kutusu"}
STAGES = {"konu": "Konu", "protokol": "Protokol", "kanit": "Kanıt",
          "inceleme": "İnceleme", "teslim": "Teslim"}
EDITABLE = set().union(*archive.GATES.values(), *archive.PUBLISHED_FILES.values())
EDITABLE.difference_update({"KUNYE.json", "tez-aday.docx"})
EDITABLE.add(ethics.FILES[0])
ROUTE = re.compile(r"/tez/([0-9a-f]{32})(?:/([a-z]+))?")
LIMIT = 2 * 1024 * 1024


def h(value):
    return escape(str(value), quote=True)


def dates(value):
    return (f'<time datetime="{h(value)}">{h(datetime.fromisoformat(value).strftime("%d.%m.%Y %H:%M"))}'
            ' UTC</time>') if value else "Bilinmiyor"


def page(title, content):
    return f"""<!doctype html><html lang="tr"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{h(title)} · ThesisCreator</title>
    <style>
    *{{box-sizing:border-box}} body{{margin:0;background:#f4f6f4;color:#172b24;font:16px/1.55 system-ui}}
    nav,main{{max-width:72rem;margin:auto;padding:1rem 1.5rem}} header{{background:#183b30}}
    nav{{display:flex;gap:1.5rem;color:white}} nav a{{color:white}}
    a{{color:#145a46}} h1{{font-size:2.25rem;line-height:1.15}}
    article,section{{background:white;border:1px solid #d9e2dd;border-radius:12px;padding:1rem;margin:1rem 0}}
    input,textarea,select,button{{font:inherit;padding:.45rem .65rem;border:1px solid #798b82;border-radius:6px}}
    button{{background:#185b46;color:white;cursor:pointer}} label{{display:block;margin:.55rem 0}}
    textarea{{width:100%;display:block;min-height:17rem}} .inline{{display:inline-block;margin:.3rem .6rem .3rem 0}}
    .muted{{color:#466158}} .actions{{display:flex;gap:.6rem;flex-wrap:wrap;align-items:center}}
    dl{{display:grid;grid-template-columns:repeat(auto-fit,minmax(10rem,1fr));gap:.5rem}}
    dt{{font-weight:600}} dd{{margin:0}} progress{{accent-color:#185b46;width:100%;max-width:16rem}}
    .comparison{{display:grid;gap:1rem;grid-template-columns:repeat(auto-fit,minmax(min(100%,22rem),1fr))}}
    </style>
    <header><nav><strong>ThesisCreator</strong><a href="/">Tezlerim</a><a href="/danisman">Danışman incelemeleri</a></nav></header>
    <main><h1>{h(title)}</h1>{content}</main></html>"""


def inputs(**values):
    return "".join(f'<input type="hidden" name="{h(name)}" value="{h(value)}">' for name, value in values.items())


def form(url, label, fields="", **values):
    return (f'<form class="inline" method="post" action="{h(url)}">{inputs(**values)}{fields}'
            f'<button>{h(label)}</button></form>')


def login_page(message=""):
    fields = ('<label>Hesap <input name="name" required autocomplete="username"></label>'
              '<label>Parola <input name="password" type="password" required autocomplete="current-password"></label>')
    return page("Giriş", f"<p>{h(message)}</p>" + form("/giris", "Giriş yap", fields))


class Web:
    def __init__(self, library, origin, converter=None, secure=True):
        self.library = library
        self.origin = origin
        self.converter = converter
        self.secure = secure

    def __call__(self, env, start):
        headers = [("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                   ("Referrer-Policy", "same-origin"),
                   ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; "
                    "script-src 'self'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")]
        if self.secure:
            headers.append(("Strict-Transport-Security", "max-age=31536000"))
        try:
            status, extra, body = self.dispatch(env)
        except Missing:
            status, extra, body = "404 Not Found", [], page("Tez bulunamadı", '<a href="/">Tezlerim</a>')
        except Conflict as error:
            status, extra, body = "409 Conflict", [], page("Kayıt çakışması", f"<p>{h(error)}</p>")
        except (ValueError, UnicodeError) as error:
            status, extra, body = "400 Bad Request", [], page("İşlem tamamlanamadı", f"<p>{h(error)}</p>")
        except OSError:
            status, extra, body = "500 Internal Server Error", [], page("Dosya işlemi tamamlanamadı", "")
        if isinstance(body, str):
            body = body.encode("utf-8")
        if not any(name == "Content-Type" for name, _ in extra):
            extra.append(("Content-Type", "text/html; charset=utf-8"))
        start(status, headers + extra + [("Content-Length", str(len(body)))])
        return [body]

    @staticmethod
    def ok(body):
        return "200 OK", [], body

    @staticmethod
    def redirect(path, *headers):
        return "303 See Other", [("Location", path), *headers], b""

    def cookie(self, value, age):
        secure = "; Secure" if self.secure else ""
        return "Set-Cookie", f"tez_oturum={value}; Path=/; Max-Age={age}; HttpOnly; SameSite=Strict{secure}"

    @staticmethod
    def parameters(raw):
        return {key: values[-1] for key, values in parse_qs(raw, keep_blank_values=True, max_num_fields=24).items()}

    def dispatch(self, env):
        method, path = env["REQUEST_METHOD"], env["PATH_INFO"]
        query = self.parameters(env.get("QUERY_STRING", ""))
        if method not in {"GET", "POST"}:
            return "405 Method Not Allowed", [("Allow", "GET, POST")], b""
        fields = {}
        if method == "POST":
            if env.get("HTTP_ORIGIN") != self.origin:
                self.library.security_event("origin_rejected")
                return "403 Forbidden", [], page("İstek reddedildi", "")
            length = int(env.get("CONTENT_LENGTH") or 0)
            if length < 0 or length > LIMIT:
                return "413 Content Too Large", [], page("Kayıt çok büyük", "")
            body = env["wsgi.input"].read(length)
            fields = self.upload_fields(env.get("CONTENT_TYPE", ""), body) if path.endswith("/belge") else (
                self.parameters(body.decode("utf-8"))
            )
        if path == "/giris" and method == "POST":
            try:
                token = self.library.login(fields.get("name", ""), fields.get("password", ""))
            except Missing as error:
                return "401 Unauthorized", [], login_page(str(error))
            return self.redirect("/", self.cookie(token, 43200))
        try:
            cookie = SimpleCookie(env.get("HTTP_COOKIE", "")).get("tez_oturum")
        except CookieError:
            cookie = None
        token = cookie.value if cookie else ""
        owner = self.library.user(token) if token else None
        if not owner:
            return self.ok(login_page()) if path in {"/", "/giris"} and method == "GET" else self.redirect("/giris")
        if path == "/cikis" and method == "POST":
            self.library.logout(token)
            return self.redirect("/giris", self.cookie("", 0))
        if path == "/editor.js" and method == "GET":
            return "200 OK", [("Content-Type", "text/javascript; charset=utf-8")], EDITOR
        if path == "/" and method == "GET":
            return self.ok(self.index(owner, query))
        if path == "/yeni":
            return self.create(owner, method, fields)
        if path == "/danisman" or path.startswith("/danisman/"):
            return self.advisor(owner, path, method, fields)
        match = ROUTE.fullmatch(path)
        if not match:
            raise Missing()
        key, action = match.groups()
        url = "/tez/" + key
        row, content = self.library.read(owner, key)
        if method == "POST":
            return self.change(owner, key, action, row, content, fields, url)
        if action in ("etik", "rapor", "arsiv", "belge") and row["status"] != "trashed":
            return self.academic_view(content, action, url, query, row)
        if action == "indir":
            if row["status"] == "trashed":
                raise Missing()
            if "surum" in query:
                _, content = self.library.read(owner, key, self.version_number(query))
            return self.download(content, query)
        if action == "surum":
            if row["status"] == "trashed":
                raise Missing()
            number = self.version_number(query)
            _, historical = self.library.read(owner, key, number)
            return self.ok(self.preview(content, historical, row, number, query, url))
        if action == "metin":
            return self.current_text(row, content, query)
        if action is None:
            return self.ok(self.detail(owner, row, content, query, url))
        raise Missing()

    @staticmethod
    def version_number(query):
        value = query.get("surum", "")
        if not re.fullmatch(r"[1-9][0-9]{0,17}", value):
            raise Missing()
        return int(value)

    def index(self, owner, query):
        status = query.get("durum", "active")
        if status not in STATUS:
            raise ValueError("Geçersiz durum filtresi.")
        q = query.get("q", "")
        options = "".join(f'<option value="{key}" {"selected" if key == status else ""}>{label}</option>'
                          for key, label in STATUS.items())
        rows = []
        for row in self.library.list(owner):
            if row["status"] != status:
                continue
            with unpack(self.library.read(owner, row["id"])[1]) as folder:
                meta, stage, count, changed = summary(folder)
            haystack = " ".join([meta["baslik"], *meta.get("etiketler", [])])
            if archive.normalize(q) not in archive.normalize(haystack):
                continue
            progress = "Tamamlandı" if stage is None else f'{STAGES[stage]} · {count}/{len(STAGES)}'
            if query.get("asama") == "complete" and stage is not None:
                continue
            if query.get("asama") == "open" and stage is None:
                continue
            rows.append(f"""<article><h2>{h(meta['baslik'])}</h2><dl>
                <div><dt>Oluşturulma</dt><dd>{dates(row['created'])}</dd></div>
                <div><dt>Son düzenleme</dt><dd>{dates(row['updated'])}</dd></div>
                <div><dt>İlerleme</dt><dd>{h(progress)}</dd></div>
                <div><dt>Durum</dt><dd>{'Yeniden değerlendirme' if changed else STATUS[status]}</dd></div>
                </dl><progress value="{count}" max="{len(STAGES)}">{count}/{len(STAGES)}</progress>
                <p><a href="/tez/{row['id']}">{'Devam et' if status == 'active' and stage else 'Tezi aç'}</a></p>
                </article>""")
        stage_options = "".join(f'<option value="{key}" {"selected" if key == query.get("asama") else ""}>{label}</option>'
                                for key, label in (("", "Tümü"), ("open", "Devam eden"), ("complete", "Tamamlanan")))
        return page("Tezlerim", f"""<div class="actions"><a href="/yeni">Yeni tez</a>{form('/cikis', 'Çıkış yap')}</div>
            <form method="get" action="/"><label>Başlık veya etiket <input name="q" value="{h(q)}"></label>
            <label>Durum <select name="durum">{options}</select></label>
            <label>Tamamlanma <select name="asama">{stage_options}</select></label>
            <button>Filtrele</button></form>{''.join(rows) or '<p>Tez bulunamadı.</p>'}""")

    def create(self, owner, method, fields):
        if method == "GET":
            options = "".join(f'<option value="{key}">{label}</option>' for key, label in archive.LEVELS.items())
            return self.ok(page("Yeni tez", form("/yeni", "Oluştur", f"""
                <label>Başlık <input name="title" required></label>
                <label>Bölüm <input name="department" required></label>
                <label>Kurum <input name="institution"></label><label>Tez dili <input name="language"></label>
                <label>Yıl <input name="year" type="number" min="1000" max="9999" required></label>
                <label>Düzey <select name="level">{options}</select></label>
                <label>Etiketler <input name="tags"></label>
                <label>Benzer kayıt kimlikleri <input name="accepted"></label>
                <label>Aynı konuda yeni tez açma gerekçesi <input name="reason"></label>
                <label><input type="checkbox" name="published" value="1"> Yayımlanmış oranlarla dönem karşılaştırması</label>""")))
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for entry in self.library.list(owner):
                row, data = self.library.read(owner, entry["id"])
                if row["status"] == "trashed":
                    continue
                with unpack(data) as folder:
                    meta, _, _, _ = summary(folder)
                    # Build the same catalogue that CLI topic matching expects.
                    target = root / meta["seviye"] / str(meta["yil"]) / meta["kimlik"]
                    target.mkdir(parents=True, exist_ok=True)
                    archive.write_json(target / "KUNYE.json", meta)
            folder = archive.create_thesis(
                fields.get("level", ""), int(fields.get("year", "")), fields.get("title", ""),
                fields.get("department", ""), [t.strip() for t in fields.get("tags", "").split(",") if t.strip()],
                fields.get("accepted", "").split(), fields.get("reason", ""), root=root,
                institution=fields.get("institution", ""), language=fields.get("language", ""),
                published=fields.get("published") == "1")
            key = self.library.create(owner, folder)
        return self.redirect("/tez/" + key)

    def detail(self, owner, row, data, query, url):
        status, base = row["status"], row["head"]
        with unpack(data) as folder:
            meta, stage, progress, changed = summary(folder)
            academic = ethics.enabled(folder)
            current = archive.gate_files(stage, archive.uses_published_evidence(folder), academic) if stage else ()
            files = sorted(EDITABLE, key=lambda name: (name not in current, name))
            selected = query.get("dosya") or next((name for name in files if name in current), "tez.json")
            if selected not in EDITABLE:
                raise Missing()
            path = folder / selected
            content = path.read_text(encoding="utf-8-sig") if path.is_file() else ""
            word, label = self.word_file(folder)
        body = f'<p>{h(STAGES[stage] if stage else "Onaylar tamamlandı")} · {progress}/{len(STAGES)}</p>'
        if status != "trashed":
            body += f'<p><a href="{url}/etik">Akademik güvenilirlik</a> · <a href="{url}/arsiv">Tez arşivini indir</a></p>'
            body += self.advisor_feedback(owner, row, url)
        if changed:
            body += f'<p>Onaylı dosya değişti: {h(changed[1])}. Aşamayı gerekçesiyle yeniden açın.</p>'
        if status == "active":
            links = " ".join(f'<a href="{url}?dosya={name}">{name}</a>' for name in files)
            body += f'<section><h2>Çalışma dosyaları</h2><p class="actions">{links}</p>'
            body += f"""<form id="editor" method="post" action="{url}/kaydet">
                {inputs(base=base, file=selected)}
                <label>{h(selected)}<textarea name="content">
{h(content)}</textarea></label>
                <button>Kaydet</button> <span id="save-status" role="status"></span></form>
                <section id="comparison" hidden>
                <label>Sunucudaki güncel metin <textarea readonly id="current-text"></textarea></label>
                <button id="retry-save" type="button">Yerel metni yeni sürüm olarak kaydet</button>
                </section>
                <script src="/editor.js" defer></script></section>"""
            body += form(url + "/baslik", "Başlığı güncelle",
                         f'<label>Başlık <input name="title" value="{h(meta["baslik"])}" required></label>', base=base)
            if changed:
                body += form(url + "/gerial", "Aşamayı yeniden aç",
                             '<label>Gerekçe <input name="reason" required></label>', base=base, stage=stage)
            elif stage and academic:
                body += form(url + "/onayla", "Bu aşamayı onaylıyorum", base=base, stage=stage)
            if stage == "inceleme" and not changed and not word:
                body += form(url + "/aday", "Word adayı oluştur", base=base)
            body += form(url + "/durum", "Arşivle", action="archive")
        if status != "active":
            body += form(url + "/durum", "Geri yükle", action="restore")
        if status != "trashed":
            body += form(url + "/durum", "Çöp kutusuna taşı", action="trash")
        else:
            body += form(url + "/durum", "Kalıcı sil",
                         '<label><input type="checkbox" name="confirm" value="1" required> Tüm sürümleri kalıcı sil</label>',
                         action="purge")
        if word and status != "trashed":
            body += f'<p><a href="{url}/indir">{label} (Word)</a>'
            if self.converter:
                body += f' · <a href="{url}/indir?format=pdf">{label} (PDF)</a>'
            body += '</p>'
        body += "<section><h2>Sürüm geçmişi</h2><ul>"
        for version in self.library.history(owner, row["id"]):
            number = version["number"]
            body += f"<li>Sürüm {number} · {dates(version['saved'])}"
            if status != "trashed":
                body += f' · <a href="{url}/surum?surum={number}">Sürümü incele</a>'
            if status == "active" and number < base:
                body += form(url + "/surum", "Sürümü geri yükle", base=base, revision=number)
            body += "</li>"
        return page(meta["baslik"], body + "</ul></section>")

    def preview(self, current, historical, row, number, query, url):
        with unpack(historical) as old_folder, unpack(current) as head_folder:
            meta, stage, progress, changed = summary(old_folder)
            files = sorted(name for name in EDITABLE
                           if (old_folder / name).is_file() or (head_folder / name).is_file())
            selected = query.get("dosya", "")
            if selected and selected not in files:
                raise Missing()
            selected = selected or next(iter(files), "")
            word, label = self.word_file(old_folder)
            body = (f'<p><a href="{url}">Teze dön</a></p><p>Sürüm {number} · '
                    f'{h(STAGES[stage] if stage else "Onaylar tamamlandı")} · {progress}/{len(STAGES)}</p>')
            if changed:
                body += f'<p>Onaylı dosya değişmiş: {h(changed[1])}.</p>'
            if word:
                download = f"{url}/indir?surum={number}"
                body += f'<p><a href="{download}">{label} (Word)</a>'
                if self.converter:
                    body += f' · <a href="{download}&amp;format=pdf">{label} (PDF)</a>'
                body += "</p>"
            if selected:
                links = " ".join(f'<a href="{url}/surum?surum={number}&amp;dosya={name}">{name}</a>'
                                 for name in files)
                body += f'<section><h2>{h(selected)}</h2><p class="actions">{links}</p><div class="comparison">'
                for folder, version in ((old_folder, number), (head_folder, row["head"])):
                    path = folder / selected
                    if path.is_file():
                        text = path.read_text(encoding="utf-8-sig", errors="replace")
                        body += f'<label>Sürüm {version}<textarea readonly>\n{h(text)}</textarea></label>'
                    else:
                        body += f"<p>Sürüm {version} bu dosyayı içermiyor.</p>"
                body += "</div></section>"
        return page(meta["baslik"], body)

    def current_text(self, row, data, query):
        name = query.get("dosya")
        if row["status"] != "active" or name not in EDITABLE:
            raise Missing()
        with unpack(data) as folder:
            path = folder / name
            text = path.read_text(encoding="utf-8-sig") if path.is_file() else ""
        return "200 OK", [("Content-Type", "application/json")], json.dumps({"revision": row["head"], "text": text})

    def change(self, owner, key, action, row, content, fields, url):
        if action == "paylas":
            operation = fields.get("izin")
            if operation not in ("ver", "kaldir"):
                raise ValueError("Danışman erişimi işlemi geçersiz.")
            self.library.advisor_share(owner, key, fields.get("danisman", ""), operation == "ver")
            return self.redirect(url)
        if action == "durum":
            change = fields.get("action")
            if change not in {"archive", "trash", "restore", "purge"}:
                raise ValueError("Geçersiz durum işlemi.")
            if change == "purge" and fields.get("confirm") != "1":
                raise ValueError("Kalıcı silme onayı gerekli.")
            self.library.lifecycle(owner, key, change)
            return self.redirect("/")
        if row["status"] != "active":
            raise Conflict("Düzenlemek için tezi geri yükleyin.")
        base = int(fields.get("base", ""))
        if base != row["head"]:
            raise Conflict("Güncel sürüm değişti. Düzenlemenizin kopyasını alın ve tezi yeniden açın.")
        if action == "surum":
            data = self.library.read(owner, key, int(fields.get("revision", "")))[1]
        else:
            with unpack(content) as folder:
                if action == "onayla" and fields.get("stage") in STAGES and ethics.enabled(folder):
                    from datetime import date

                    if fields["stage"] == "teslim":
                        dossier = archive.read_json(folder / ethics.FILES[0])
                        decision = ethics.object_at(dossier, "danisman")
                        if decision.get("saglayici") == "tezlerim":
                            candidate = folder / ethics.CANDIDATE
                            note = self.library.advisor_approval(owner, key, decision.get("karar_id"),
                                                                 archive.digest(candidate) if candidate.is_file() else "")
                            if decision.get("kisi") != note["advisor"] or decision.get("tarih") != note["saved"][:10]:
                                raise ValueError("Danışman kanıtı hesap kaydıyla uyuşmuyor.")
                    archive.approve(folder, fields["stage"], owner, date.today().isoformat(), root=folder)
                elif action == "etikbaslat":
                    ethics.activate(folder, folder)
                elif action == "belge" and ethics.enabled(folder):
                    from .intake import store_document

                    filename, data = fields.get("belge", ("", b""))
                    store_document(folder, filename, data, fields.get("tur", ""), folder)
                elif action == "katki" and ethics.enabled(folder):
                    from datetime import date

                    event = {name: fields.get(name, "") for name in (
                        "asama", "bolum", "amac", "icerik", "degisiklik", "dosya",
                    )}
                    event.update(kisi=owner, tur="ogrenci", tarih=date.today().isoformat())
                    ethics.append_event(folder, event, folder)
                elif action == "kararal" and ethics.enabled(folder):
                    self.record_advisor_approval(owner, key, folder, int(fields.get("karar", "0")))
                else:
                    self.edit(folder, action, fields)
                data, _ = pack(folder)
        revision = self.library.save(owner, key, base, data)
        if action == "kaydet" and fields.get("autosave") == "1":
            return "200 OK", [("Content-Type", "application/json")], json.dumps({"revision": revision})
        tail = f'?dosya={fields["file"]}' if action == "kaydet" else ""
        return self.redirect(url + "/etik" if action in ("etikbaslat", "belge", "katki") else url + tail)

    @staticmethod
    def edit(folder, action, fields):
        if action == "kaydet" and fields.get("file") in EDITABLE:
            path = folder / fields["file"]
            text = fields.get("content", "")
            if path.suffix == ".json":
                if not isinstance(json.loads(text), dict):
                    raise ValueError("JSON girdisi bir nesne olmalı.")
            path.write_bytes(text.encode("utf-8"))
        elif action == "baslik":
            title = fields.get("title", "").strip()
            if not title:
                raise ValueError("Başlık boş bırakılamaz.")
            path = folder / "KUNYE.json"
            meta = archive.read_json(path)
            meta["baslik"] = title
            archive.write_json(path, meta)
        elif action == "gerial" and fields.get("stage") in STAGES:
            archive.reopen(folder, fields["stage"], fields.get("reason", ""), root=folder)
        elif action == "aday":
            from .__main__ import build_candidate
            build_candidate(folder, False, root=folder)
        else:
            raise Missing()

    @staticmethod
    def word_file(folder):
        state = archive.state_at(folder)
        candidate = folder / "tez-aday.docx"
        final = not archive.next_gate(state) and not archive.first_changed(folder, state)
        if final and ethics.enabled(folder):
            final = ethics.evaluate(folder)["hazir"]
        if final:
            output = folder / "cikti" / "tez.docx"
            approved = state["onaylar"][-1]["dosyalar"]["tez-aday.docx"]
            if output.is_file() and archive.digest(output) == approved:
                return output, "Onaylı tez"
            return candidate, "Onaylı tez"
        return (candidate, "Taslak") if candidate.is_file() else (None, "")

    def download(self, data, query):
        kind = query.get("format", "docx")
        with unpack(data) as folder:
            word, _ = self.word_file(folder)
            if not word or kind not in {"docx", "pdf"}:
                raise Missing()
            if kind == "docx":
                result = word.read_bytes()
                mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            else:
                if not self.converter:
                    raise ValueError("PDF dönüştürücüsü yapılandırılmamış.")
                from .intake import check_docx

                check_docx(word, allow_web_links=True)
                with TemporaryDirectory() as directory:
                    work = Path(directory)
                    source = work / "tez.docx"
                    source.write_bytes(word.read_bytes())
                    try:
                        subprocess.run([self.converter, f"-env:UserInstallation={(work / 'profile').as_uri()}",
                                        "--headless", "--convert-to", "pdf", "--outdir", str(work),
                                        str(source)], check=True, timeout=90, capture_output=True)
                        result = (work / "tez.pdf").read_bytes()
                    except (OSError, subprocess.SubprocessError) as error:
                        raise ValueError("PDF dönüştürme tamamlanamadı.") from error
                    if not result.startswith(b"%PDF-") or not result.rstrip().endswith(b"%%EOF"):
                        raise ValueError("Dönüştürücü geçerli bir PDF çıktısı üretmedi.")
                mime = "application/pdf"
        return "200 OK", [("Content-Type", mime), ("Content-Disposition", f'attachment; filename="tez.{kind}"')], result


    @staticmethod
    def attachment(data, mime, filename):
        return "200 OK", [("Content-Type", mime), ("Content-Disposition", f'attachment; filename="{filename}"')], data

    @staticmethod
    def ethics_panel(result):
        from .ethics_report import report_sections

        return "".join(
            f'<section><h2>{h(title)}</h2><ul>' + "".join(f"<li>{h(row)}</li>" for row in rows) + "</ul></section>"
            for title, rows in report_sections(result)
        )

    @staticmethod
    def upload_fields(content_type, body):
        if not content_type.startswith("multipart/form-data;") or any(c in content_type for c in "\r\n"):
            raise ValueError("PDF veya DOCX dosyası seçin.")
        message = BytesParser(policy=policy.default).parsebytes(
            f"Content-Type: {content_type}\r\n\r\n".encode("ascii") + body
        )
        fields = {}
        for part in message.iter_parts():
            key = part.get_param("name", header="Content-Disposition")
            if key not in ("base", "tur", "belge") or key in fields or part.is_multipart():
                raise ValueError("Belge formu geçersiz.")
            data = part.get_payload(decode=True) or b""
            fields[key] = (part.get_filename() or "", data) if key == "belge" else data.decode("utf-8")
        return fields

    def academic_view(self, content, action, url, query, row):
        from .ethics_report import export

        if action == "arsiv":
            return self.attachment(content, "application/zip", "tez-arsivi.zip")
        with unpack(content) as folder:
            if action == "belge":
                filename = query.get("dosya", "")
                if not re.fullmatch(r"(kilavuz|izin|danisman|benzerlik|veri)-[a-f0-9]{64}\.txt", filename):
                    raise Missing()
                path = folder / "belgeler" / filename
                if not path.is_file():
                    raise Missing()
                return self.ok(page("Belgeden çıkarılan metin",
                                    f'<p><a href="{url}/etik">Etik kayda dön</a></p><p>Kanıt kimliği {h(path.stem)}</p>'
                                    f'<textarea readonly>{h(path.read_text(encoding="utf-8"))}</textarea>'))
            stored = sorted(path.name for path in (folder / "belgeler").glob("*.txt"))
            academic = ethics.enabled(folder)
            stage = archive.next_gate(archive.state_at(folder))
            result = ethics.evaluate(folder)
        if action == "etik":
            links = (f'<p><a href="{url}">Teze dön</a> · <a href="{url}/rapor">Word raporu</a> · '
                     f'<a href="{url}/rapor?format=pdf">PDF raporu</a> · '
                     f'<a href="{url}/rapor?beyan=1">Beyan taslağı</a></p>')
            if row["status"] == "active" and academic:
                links += f"""<form action="{url}/belge" method="post" enctype="multipart/form-data">
                    {inputs(base=row["head"])}
                    <label>Belge türü <select name="tur"><option value="kilavuz">Kılavuz</option>
                    <option value="izin">İzin</option><option value="danisman">Danışman</option>
                    <option value="benzerlik">Benzerlik</option><option value="veri">Veri kanıtı</option></select></label>
                    <label>PDF veya Word belgesi <input name="belge" type="file" accept=".pdf,.docx" required></label>
                    <button>Yerel çalışma kaydına yükle</button></form>"""
                stages = "".join(f'<option value="{item}">{h(item.replace("_", " "))}</option>'
                                 for item in ethics.MILESTONES)
                files = "".join(f'<option value="{name}">{name}</option>' for name in ethics.EVENT_FILES)
                links += "<section><h2>Öğrenci katkısını kaydet</h2>" + form(
                    url + "/katki", "Katkıyı kaydet", f"""
                    <label>Aşama <select name="asama">{stages}</select></label>
                    <label>Eser <select name="dosya">{files}</select></label>
                    <label>Bölüm <input name="bolum" required></label>
                    <label>Amaç <input name="amac" required></label>
                    <label>Öğrenci girdisi veya değerlendirmesi <input name="icerik" required></label>
                    <label>Yapılan değişiklik ve gerekçe <input name="degisiklik" required></label>""",
                    base=row["head"],
                ) + "</section>"
            elif row["status"] == "active" and stage:
                links += form(url + "/etikbaslat", "Akademik güvenilirliği başlat", base=row["head"])
            if stored:
                links += '<section><h2>Yüklenen belgeler</h2><ul>' + "".join(
                    f'<li><a href="{url}/belge?dosya={h(name)}">{h(name)}</a></li>' for name in stored
                ) + "</ul></section>"
            return self.ok(page("Akademik güvenilirlik", links + self.ethics_panel(result)))
        kind = query.get("format", "docx")
        if kind not in ("docx", "pdf"):
            raise Missing()
        declaration = query.get("beyan") == "1"
        mime = "application/pdf" if kind == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        filename = "yz-beyan" if declaration else "etik-rapor"
        return self.attachment(export(result, kind, declaration=declaration), mime, f"{filename}.{kind}")

    def advisor_feedback(self, owner, row, url):
        grants, notes = self.library.advisor_feedback(owner, row["id"])
        body = "<section><h2>Danışman geri bildirimi</h2>"
        if row["status"] == "active":
            body += form(url + "/paylas", "Akademik rapor erişimi ver",
                         '<label>Danışman hesap adı <input name="danisman" required></label>', izin="ver")
            for item in grants:
                body += form(url + "/paylas", f"{item['advisor']} erişimini kaldır",
                             danisman=item["advisor"], izin="kaldir")
        body += "<ul>"
        for note in notes:
            current = "güncel" if note["revision"] == row["head"] else "önceki sürüm"
            body += (f'<li>{h(note["advisor"])} · Sürüm {note["revision"]} ({current}) · '
                     f'{h(note["decision"])} · {h(note["note"])}')
            if note["decision"] == "onay" and row["status"] == "active":
                body += form(url + "/kararal", "Onayı etik kayda bağla", base=row["head"], karar=note["id"])
            body += "</li>"
        return body + "</ul></section>"

    def advisor(self, user, url, method, fields):
        if url == "/danisman" and method == "GET":
            rows = []
            for item in self.library.advisor_list(user):
                try:
                    _, data = self.library.advisor_read(user, item["id"])
                except Missing:
                    continue
                with unpack(data) as folder:
                    label = archive.read_json(folder / "KUNYE.json")["baslik"]
                rows.append(f'<li><a href="/danisman/{item["id"]}">{h(label)}</a></li>')
            return self.ok(page("Danışman incelemeleri", "<ul>" + "".join(rows) + "</ul>"))
        match = re.fullmatch(r"/danisman/([0-9a-f]{32})", url)
        if not match:
            raise Missing()
        key = match[1]
        row, content = self.library.advisor_read(user, key)
        if method == "POST":
            self.library.advisor_note(user, key, int(fields.get("revision", "0")),
                                      fields.get("decision"), fields.get("note", ""))
            return self.redirect(url)
        with unpack(content) as folder:
            result = ethics.evaluate(folder)
            _, stage, progress, _ = summary(folder)
        body = f'<p>İlerleme {progress}/{len(STAGES)} · {h(STAGES.get(stage, "Tamamlandı"))}</p>'
        body += self.ethics_panel(result)
        body += form(url, "Kararı kaydet", """
            <label>Karar <select name="decision"><option value="yorum">Geri bildirim</option>
            <option value="duzeltme">Düzeltme iste</option><option value="onay">Bu sürümü onayla</option></select></label>
            <label>Gerekçe ve ilgili bölüm <textarea name="note" maxlength="5000" required></textarea></label>""",
                     revision=row["head"])
        return self.ok(page("Danışman incelemesi", body))

    def record_advisor_approval(self, owner, key, folder, note_id):
        dossier_path = folder / ethics.FILES[0]
        dossier = archive.read_json(dossier_path)
        candidate_path = folder / ethics.CANDIDATE
        candidate = archive.digest(candidate_path) if candidate_path.is_file() else ""
        note = self.library.advisor_approval(owner, key, note_id, candidate)
        name = f"danisman-karari-{note_id}.json"
        archive.write_json(folder / name, note)
        dossier["danisman"] = {
            "durum": "onayli", "saglayici": "tezlerim", "karar_id": note_id, "kisi": note["advisor"],
            "tarih": note["saved"][:10], "aday_sha256": candidate,
            "kanit": {"dosya": name, "sha256": archive.digest(folder / name), "konum": f"Sürüm {note['revision']}"},
        }
        archive.write_json(dossier_path, dossier)


EDITOR = """
const editor = document.querySelector('#editor');
const content = editor.elements.content;
const status = document.querySelector('#save-status');
let saved = content.value;
let pending;
let saving = false;
let conflict = false;
function schedule() {
  clearTimeout(pending);
  if (!conflict) pending = setTimeout(save, 800);
}
async function save() {
  if (saving || conflict || content.value === saved) return;
  saving = true;
  const value = content.value;
  const fields = new URLSearchParams(new FormData(editor));
  fields.set('autosave', '1');
  status.textContent = 'Kaydediliyor…';
  try {
    const response = await fetch(editor.action, {method: 'POST', body: fields});
    if (response.status === 409) {
      conflict = true;
      status.textContent = 'Tez değişti. Düzenlemeniz bu alanda duruyor.';
      const url = new URL(editor.action);
      url.pathname = url.pathname.replace(/kaydet$/, 'metin');
      url.searchParams.set('dosya', editor.elements.file.value);
      const current = await fetch(url);
      if (current.ok && !current.redirected) {
        const latest = await current.json();
        document.querySelector('#current-text').value = latest.text;
        document.querySelector('#comparison').hidden = false;
        document.querySelector('#retry-save').onclick = () => {
          editor.elements.base.value = latest.revision;
          document.querySelector('#comparison').hidden = true;
          conflict = false;
          save();
        };
      }
    } else if (!response.ok || response.redirected) {
      status.textContent = 'Kayıt başarısız. Girdiyi veya oturumunuzu kontrol edip yeniden deneyin.';
    } else {
      editor.elements.base.value = (await response.json()).revision;
      saved = value;
      for (const base of document.querySelectorAll('input[name=base]')) {
        base.value = editor.elements.base.value;
      }
      status.textContent = 'Kaydedildi.';
    }
  } catch {
    status.textContent = 'Bağlantı kesildi. Kaydet düğmesiyle yeniden deneyin.';
  } finally {
    saving = false;
    if (content.value !== value) schedule();
  }
}
content.addEventListener('input', schedule);
editor.addEventListener('submit', event => { event.preventDefault(); save(); });
window.addEventListener('beforeunload', event => {
  if (content.value !== saved) event.preventDefault();
});
"""
