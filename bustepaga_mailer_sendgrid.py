# -*- coding: utf-8 -*-
"""
Web app Flask per inviare buste paga via SendGrid
— UI moderna (bianco/nero/celeste), multi‑riga destinatari, invio batch, testo email predefinito —

ATTENZIONE: questa versione include l'API key nel codice solo per semplicità di test.
Per produzione, sposta la chiave in variabili d'ambiente.
"""

import os
import base64
import tempfile
import traceback
from datetime import datetime
from typing import Optional

from flask import Flask, request, render_template_string, redirect, url_for, flash
from werkzeug.utils import secure_filename
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import (
    Mail, Email, To, Content,
    Attachment, FileContent, FileName, FileType, Disposition
)

# === API KEY SENDGRID (fornita dall'utente) ===
SENDGRID_API_KEY = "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"

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret-key-change-me")
UPLOAD_DIR = os.path.join(tempfile.gettempdir(), "bustepaga_uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ————— UI TEMPLATE —————
HTML_TEMPLATE = r"""
<!doctype html>
<html lang="it">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Invio Buste Paga — Ideal Consulting</title>
  <style>
    :root {
      --bg: #0b0b0c;            /* nero profondo */
      --card: #101114;          /* quasi nero */
      --ink: #0b0b0c;           /* nero testo su sfondo chiaro */
      --fg: #f8fafc;            /* bianco sporco */
      --muted: #cbd5e1;         /* grigio chiaro */
      --celeste: #35b5ff;       /* celeste vivo */
      --celeste-weak: #9ad9ff;  /* celeste tenue */
      --line: #1f2937;
      --ok: #22c55e;
      --err: #ef4444;
    }
    * { box-sizing: border-box; }
    html, body { margin:0; padding:0; background: var(--bg); color: var(--fg); font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Ubuntu, Cantarell, Noto Sans, Arial; }
    a { color: var(--celeste); text-decoration: none; }

    .topbar {
      position: sticky; top:0; z-index: 20;
      background: linear-gradient(180deg, #0b0b0c, rgba(11,11,12,.8));
      border-bottom: 1px solid var(--line);
      display:flex; align-items:center; justify-content:space-between;
      padding: 14px 18px;
    }
    .brand { display:flex; gap:10px; align-items:center; }
    .logo {
      width: 36px; height: 36px; border-radius: 9px; background: var(--celeste);
      box-shadow: 0 0 0 4px rgba(53,181,255,.2);
    }
    .title { font-weight: 800; letter-spacing:.2px; }
    .subtitle { color: var(--celeste-weak); font-size: 12px; }

    .container { max-width: 1100px; margin: 24px auto 80px; padding: 0 18px; }
    .card {
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 18px;
      box-shadow: 0 30px 80px rgba(0,0,0,.35);
    }
    h1 { margin: 0 0 6px; font-size: 26px; }
    h2 { margin: 18px 0 10px; font-size: 18px; color: var(--celeste-weak); }

    .grid { display: grid; grid-template-columns: repeat(12, 1fr); gap: 12px; }
    .col-3{grid-column: span 3;} .col-4{grid-column: span 4;} .col-6{grid-column: span 6;} .col-8{grid-column: span 8;} .col-12{grid-column: span 12;}

    label { display:block; font-size: 12px; color: var(--muted); margin-bottom:6px; }
    input[type=text], input[type=email], textarea {
      width: 100%; background: #0b0c10; color: var(--fg);
      border: 1px solid #232635; border-radius: 12px; padding: 12px 12px; outline: none;
      transition: border .2s, box-shadow .2s;
    }
    input:focus, textarea:focus { border-color: var(--celeste); box-shadow: 0 0 0 4px rgba(53,181,255,.12); }
    textarea { min-height: 140px; resize: vertical; }

    .btn { appearance: none; border: 1px solid transparent; border-radius: 12px; padding: 10px 14px; font-weight: 700; cursor: pointer; }
    .btn-primary { background: var(--celeste); color: #001018; }
    .btn-ghost { background: transparent; color: var(--fg); border-color: #2c344b; }
    .btn-danger { background: #0f0c0c; color: #fff; border-color: #3a1c22; }
    .btn:hover { filter: brightness(1.05); }

    table { width:100%; border-collapse: collapse; overflow: hidden; border-radius: 14px; border: 1px solid var(--line); }
    thead th { background: #0f1117; color: var(--muted); font-weight: 600; font-size: 12px; text-transform: uppercase; letter-spacing: .6px; }
    th, td { padding: 10px; border-bottom: 1px solid var(--line); }

    .row-actions { display:flex; gap:8px; }
    .muted { color: var(--muted); font-size: 12px; }

    .flash { padding: 12px 14px; border-radius: 12px; margin: 12px 0; border: 1px solid; }
    .flash-success { background: #031e12; border-color: #0e4430; color: #bfffe8; }
    .flash-error { background: #2a0f12; border-color: #5a2227; color: #ffd6db; }

    .footer { margin-top: 18px; text-align:right; color: var(--muted); font-size: 12px; }
    .powered { color: var(--celeste); font-weight: 800; }

    .pill { font-size: 11px; border: 1px dashed #2d364c; padding: 6px 10px; border-radius: 999px; color: var(--celeste-weak); }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <div class="logo" aria-hidden="true"></div>
      <div>
        <div class="title">Buste Paga Mailer</div>
        <div class="subtitle">Invio batch — SendGrid</div>
      </div>
    </div>
    <div class="pill">UI: bianco / nero / celeste</div>
  </header>

  <main class="container">
    <section class="card">
      <h1>Invio buste paga</h1>
      <p class="muted">Compila mittente e messaggio, aggiungi i destinatari con i rispettivi PDF e invia tutto in un click.</p>

      {% with messages = get_flashed_messages(with_categories=true) %}
        {% if messages %}
          {% for category, message in messages %}
            <div class="flash {{ 'flash-success' if category=='success' else 'flash-error' }}">{{ message|safe }}</div>
          {% endfor %}
        {% endif %}
      {% endwith %}

      <form method="post" action="{{ url_for('send_emails') }}" enctype="multipart/form-data" id="mailer-form">
        <h2>Mittente e messaggio</h2>
        <div class="grid">
          <div class="col-6">
            <label>Email mittente</label>
            <input type="email" name="from_email" placeholder="hr@azienda.it" required />
          </div>
          <div class="col-6">
            <label>Nome mittente (opzionale)</label>
            <input type="text" name="from_name" placeholder="Ufficio HR" />
          </div>
          <div class="col-12">
            <label>Oggetto</label>
            <input type="text" name="subject" value="La tua busta paga {{'{{mese}}'}}" required />
          </div>
          <div class="col-12">
            <label>Testo dell'email (placeholder: {{'{{nome}}'}}, {{'{{mese}}'}})</label>
            <textarea name="body">Buongiorno {{'{{nome}}'}},

di seguito trovi in allegato la tua busta paga relativa a {{'{{mese}}'}}.
Per qualsiasi chiarimento rispondi a questa email.

Cordiali saluti,
Ufficio HR</textarea>
          </div>
        </div>

        <h2>Destinatari</h2>
        <div style="display:flex; justify-content:space-between; align-items:center; margin: 8px 0 12px;">
          <span class="muted">Aggiungi una riga per ogni persona ed allega il relativo PDF.</span>
          <div>
            <button type="button" class="btn btn-ghost" onclick="addRow()">+ Aggiungi riga</button>
            <button type="button" class="btn btn-ghost" onclick="importCSV()">Import CSV</button>
          </div>
        </div>

        <table id="recipients-table">
          <thead>
            <tr>
              <th style="width:22%">Nome</th>
              <th style="width:26%">Email</th>
              <th style="width:18%">Mese</th>
              <th style="width:24%">Allegato (PDF)</th>
              <th style="width:10%">Azioni</th>
            </tr>
          </thead>
          <tbody id="recipients-body"></tbody>
        </table>
        <div class="muted" style="margin-top:6px">CSV: colonne <code>nome,email,mese</code>. Dopo l'import, associa i PDF riga per riga.</div>

        <input type="hidden" name="rows_count" id="rows_count" value="0" />

        <div style="display:flex; gap:10px; justify-content:flex-end; margin-top:16px;">
          <button type="button" class="btn btn-ghost" onclick="previewSummary()">Anteprima</button>
          <button type="submit" class="btn btn-primary">Invia tutto</button>
        </div>
      </form>

      <div class="footer">Powered by <span class="powered">Ideal Consulting</span></div>
    </section>
  </main>

  <input class="sr" type="file" id="csvInput" accept=".csv" style="position:absolute;left:-10000px;" />

  <script>
    let rowIndex = 0;

    function addRow(data={nome:'', email:'', mese:''}) {
      const tbody = document.getElementById('recipients-body');
      const tr = document.createElement('tr');
      const idx = rowIndex++;
      tr.id = `row_${idx}`;
      tr.innerHTML = `
        <td><input type="text" name="nome_${idx}" placeholder="Mario Rossi" required /></td>
        <td><input type="email" name="email_${idx}" placeholder="mario.rossi@azienda.it" required /></td>
        <td><input type="text" name="mese_${idx}" placeholder="Agosto 2025" /></td>
        <td><input type="file" name="file_${idx}" accept="application/pdf" required /></td>
        <td class="row-actions"><button type="button" class="btn btn-danger" onclick="removeRow(${idx})">Rimuovi</button></td>
      `;
      tbody.appendChild(tr);
      // set values if provided
      if (data.nome) document.querySelector(`[name=nome_${idx}]`).value = data.nome;
      if (data.email) document.querySelector(`[name=email_${idx}]`).value = data.email;
      if (data.mese) document.querySelector(`[name=mese_${idx}]`).value = data.mese;
      document.getElementById('rows_count').value = rowIndex;
    }

    function removeRow(i){
      const tr = document.getElementById(`row_${i}`);
      if (tr) tr.remove();
    }

    function importCSV(){
      const input = document.getElementById('csvInput');
      input.onchange = (e)=>{
        const file = e.target.files[0];
        if (!file) return;
        const reader = new FileReader();
        reader.onload = ()=>{
          const text = reader.result; // expected: nome,email,mese
          const lines = text.split(/\r?\n/).filter(l=>l.trim().length>0);
          for (let i=0;i<lines.length;i++){
            const parts = lines[i].split(',');
            if (parts.length>=2){
              addRow({nome: parts[0].trim(), email: parts[1].trim(), mese: (parts[2]||'').trim()});
            }
          }
        };
        reader.readAsText(file, 'UTF-8');
      };
      input.click();
    }

    function previewSummary(){
      const n = document.querySelectorAll('#recipients-body tr').length;
      alert(`Destinatari in elenco: ${n}.\\nVerrà inviato un messaggio a ciascuno con il relativo PDF.`);
    }

    // riga iniziale
    window.addEventListener('DOMContentLoaded', ()=> addRow());
  </script>
</body>
</html>
"""

# ————— BACKEND —————

def render_placeholders(template: str, nome: str, mese: str) -> str:
    return (template or "").replace("{{nome}}", nome).replace("{{mese}}", mese or "")


def send_via_sendgrid(
    api_key: str,
    from_email: str,
    from_name: Optional[str],
    to_email: str,
    subject: str,
    body_text: str,
    attachment_path: Optional[str],
    attachment_filename: Optional[str],
):
    sg = SendGridAPIClient(api_key)
    from_obj = Email(email=from_email, name=from_name) if from_name else Email(email=from_email)
    to_obj = To(email=to_email)
    content = Content("text/plain", body_text)
    mail = Mail(from_email=from_obj, to_emails=to_obj, subject=subject, plain_text_content=content)

    if attachment_path and os.path.exists(attachment_path):
        with open(attachment_path, 'rb') as f:
            data = f.read()
        encoded = base64.b64encode(data).decode()
        attachment = Attachment(
            FileContent(encoded),
            FileName(attachment_filename or os.path.basename(attachment_path)),
            FileType("application/pdf"),
            Disposition("attachment"),
        )
        mail.attachment = attachment

    response = sg.send(mail)
    if response.status_code // 100 != 2:
        raise RuntimeError(f"SendGrid response {response.status_code}: {response.body}")


@app.route("/", methods=["GET"])
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route("/send", methods=["POST"])
def send_emails():
    try:
        from_email = request.form.get("from_email", "").strip()
        from_name = (request.form.get("from_name") or "").strip() or None
        subject_tmpl = request.form.get("subject", "").strip()
        body_tmpl = request.form.get("body", "").strip()
        rows_count = int(request.form.get("rows_count", 0))

        if not from_email:
            flash("Email mittente mancante.", "error")
            return redirect(url_for('index'))

        sent = 0
        errors = []

        for i in range(rows_count):
            nome = request.form.get(f"nome_{i}")
            email = request.form.get(f"email_{i}")
            mese = request.form.get(f"mese_{i}") or ""
            file_storage = request.files.get(f"file_{i}")

            # Se la riga è stata rimossa, i campi potrebbero essere None
            if not (nome and email and file_storage):
                continue

            filename = secure_filename(file_storage.filename)
            save_name = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{i}_{filename}"
            save_path = os.path.join(UPLOAD_DIR, save_name)
            file_storage.save(save_path)

            subject = render_placeholders(subject_tmpl, nome, mese)
            body = render_placeholders(body_tmpl, nome, mese)

            try:
                send_via_sendgrid(
                    api_key=SENDGRID_API_KEY,
                    from_email=from_email,
                    from_name=from_name,
                    to_email=email,
                    subject=subject,
                    body_text=body,
                    attachment_path=save_path,
                    attachment_filename=filename,
                )
                sent += 1
            except Exception as e:
                errors.append(f"{nome} &lt;{email}&gt;: {type(e).__name__} — {str(e)}")
            finally:
                try:
                    if os.path.exists(save_path):
                        os.remove(save_path)
                except Exception:
                    pass

        if errors:
            flash(f"Inviati {sent} messaggi. Alcuni errori:<br>" + "<br>".join(errors), "error")
        else:
            flash(f"Operazione completata: {sent} email inviate.", "success")

    except Exception as e:
        traceback.print_exc()
        flash(f"Invio fallito: {type(e).__name__} — {str(e)}", "error")

    return redirect(url_for('index'))


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=True)

