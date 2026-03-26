"""
Servidor Flask — Relatório de Estoque FBA Rubber Fit
Hospedado no Railway. Chamado pelo Make a cada 4 dias.

Endpoint: GET /relatorio
Retorna o HTML do relatório atualizado com dados ao vivo do Windsor.ai
"""

import os
import requests
from datetime import datetime
from flask import Flask, Response

app = Flask(__name__)

# ─── Configurações (variáveis de ambiente no Railway) ────────────────────────
WINDSOR_API_KEY  = os.environ.get("WINDSOR_API_KEY", "")
WINDSOR_ACCOUNT  = "ARJ2PSJXBX6MD-BR"
WINDSOR_BASE_URL = "https://connectors.windsor.ai/amazon_sp"
SECRET_TOKEN     = os.environ.get("SECRET_TOKEN", "mude-esse-token")  # segurança básica


# ─── Busca dados do Windsor ──────────────────────────────────────────────────
def buscar_estoque():
    """Busca inventário: disponível, total FBA, a caminho."""
    params = {
        "api_key": WINDSOR_API_KEY,
        "account_id": WINDSOR_ACCOUNT,
        "date_preset": "last_1d",
        "fields": ",".join([
            "fba_myi_unsuppressed_inventory_data__sku",
            "fba_myi_unsuppressed_inventory_data__product_name",
            "fba_myi_unsuppressed_inventory_data__afn_fulfillable_quantity",
            "fba_myi_unsuppressed_inventory_data__afn_total_quantity",
            "fba_myi_unsuppressed_inventory_data__afn_inbound_working_quantity",
            "fba_myi_unsuppressed_inventory_data__afn_inbound_shipped_quantity",
            "fba_myi_unsuppressed_inventory_data__your_price",
        ])
    }
    r = requests.get(WINDSOR_BASE_URL, params=params, timeout=60)
    r.raise_for_status()
    return r.json().get("data", [])


def buscar_vendas():
    """Busca vendas 30d e inbound do planning data."""
    params = {
        "api_key": WINDSOR_API_KEY,
        "account_id": WINDSOR_ACCOUNT,
        "date_preset": "last_1d",
        "fields": ",".join([
            "fba_inventory_planning_data__available",
            "fba_inventory_planning_data__inbound_shipped",
            "fba_inventory_planning_data__units_shipped_t30",
            "fba_inventory_planning_data__featuredoffer_price",
        ])
    }
    r = requests.get(WINDSOR_BASE_URL, params=params, timeout=60)
    r.raise_for_status()
    return r.json().get("data", [])


def cruzar_dados(estoque, vendas):
    """
    Cruza inventário (tem SKU) com planning (não tem SKU).
    Estratégia: cruzamento por preço único + combinação av+sh onde possível.
    Retorna lista de dicts com todos os campos necessários.
    """
    from collections import defaultdict

    # Indexar estoque por SKU
    inv = {}
    for row in estoque:
        sku = row.get("fba_myi_unsuppressed_inventory_data__sku")
        if not sku:
            continue
        inv[sku] = {
            "sku":  sku,
            "name": row.get("fba_myi_unsuppressed_inventory_data__product_name", sku),
            "av":   int(row.get("fba_myi_unsuppressed_inventory_data__afn_fulfillable_quantity") or 0),
            "tot":  int(row.get("fba_myi_unsuppressed_inventory_data__afn_total_quantity") or 0),
            "sh":   int(row.get("fba_myi_unsuppressed_inventory_data__afn_inbound_shipped_quantity") or 0),
            "p":    float(row.get("fba_myi_unsuppressed_inventory_data__your_price") or 0),
            "s30":  None,
        }

    # Mapear preço → skus (para detectar preço único)
    price_to_skus = defaultdict(list)
    for sku, d in inv.items():
        if d["p"] > 0:
            price_to_skus[round(d["p"], 2)].append(sku)

    # Cruzar vendas por preço único
    for row in vendas:
        price = round(float(row.get("fba_inventory_planning_data__featuredoffer_price") or 0), 2)
        s30   = row.get("fba_inventory_planning_data__units_shipped_t30")
        if price and s30 is not None:
            skus_com_preco = price_to_skus.get(price, [])
            if len(skus_com_preco) == 1:
                inv[skus_com_preco[0]]["s30"] = int(s30)

    return list(inv.values())


# ─── Categorias por SKU ──────────────────────────────────────────────────────
CATEGORIAS = {
    "2ROLO30CMPP":"Rolos","BAST45PRET":"Rolos","BASTAOROLOPRET":"Rolos",
    "KIT3ROLOSVER":"Rolos","KITMASSAG4PC":"Rolos","ROL45CMPRET":"Rolos","ROLO30ESPUMAPRET":"Rolos",
    "BOLA33EQPRET":"Bolas","BOLAPIL25CINZA":"Bolas","BOLAPIL55AZUL":"Bolas",
    "BOLAPIL55PRETA":"Bolas","BOLAPIL65AZUL":"Bolas","BOLAPIL65PRETA":"Bolas",
    "BOLAPIL75AZUL":"Bolas","BOSU46CINZA":"Bolas","BOSU46PRETA":"Bolas",
    "KITELAS11COL":"Elásticos","KITELAS11VER":"Elásticos","KITSUPBANDPRETO":"Elásticos",
    "KITSUPBANDVER":"Elásticos","MINIBAND5ROSA":"Elásticos","MINIBANDAZUL":"Elásticos",
    "FKINAZUL":"Elásticos","FKINBEGE":"Elásticos","FKINPRETO":"Elásticos",
    "FKINROSA":"Elásticos","FKINROXA":"Elásticos",
    "TAPEIOGAPRETO":"Tapetes","TAPEIOGAROXO":"Tapetes","TAPETETPEROSA":"Tapetes",
    "TAPETETPEVERDE":"Tapetes","STEPCINZA":"Tapetes",
    "BARRAPORTALISA":"Cordas & Aces.","CORDAPRORUB":"Cordas & Aces.",
    "CORSPEEDPRET":"Cordas & Aces.","KITFUNCIONAL10":"Cordas & Aces.","NAVAL9M038":"Cordas & Aces.",
    "GYROBALL":"Fitness & Recovery","HANDGRIP100KG":"Fitness & Recovery",
    "ICEBATH":"Fitness & Recovery","OCNATADULPRET":"Fitness & Recovery",
    "OCULESPAZUL":"Fitness & Recovery","OCULESPRATA":"Fitness & Recovery","OCULESPRETO":"Fitness & Recovery",
    "GRIPCINZA":"Luvas","GRIPPRETO":"Luvas","LUVACINZAG":"Luvas","LUVACINZAGG":"Luvas",
    "LUVACINZAM":"Luvas","LUVACINZAP":"Luvas","STRAPJOEPRETA":"Luvas","STRAPMAO":"Luvas",
}
# Joelheiras e tornozeleiras e cotoveleiras — prefixo
for sku_prefix, cat in [("JOE","Joelheiras"),("TOR","Tornozeleiras"),("COT","Cotoveleiras")]:
    for sku in list(CATEGORIAS.keys()):
        pass  # já mapeados abaixo

def get_cat(sku):
    if sku in CATEGORIAS:
        return CATEGORIAS[sku]
    if sku.startswith("JOE") or sku.startswith("JOEF") or sku.startswith("JOES"):
        return "Joelheiras"
    if sku.startswith("TOR"):
        return "Tornozeleiras"
    if sku.startswith("COT"):
        return "Cotoveleiras"
    return "Outros"


# ─── Geração do HTML ─────────────────────────────────────────────────────────
CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Inter',system-ui,sans-serif;background:#f4f5f7;color:#111;font-size:13px}
.topbar{background:#fff;border-bottom:1px solid #e2e5ea;padding:14px 20px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.topbar h1{font-size:15px;font-weight:700}
.topbar p{font-size:11px;color:#9ca3af;margin-top:2px}
.controls{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-left:auto}
.controls input,.controls select{border:1px solid #d1d5db;border-radius:6px;padding:6px 10px;font-size:12px;outline:none;font-family:inherit;background:#fff}
.controls input{width:200px}
.fonte{background:#fffbeb;border-bottom:1px solid #fde68a;padding:8px 20px;font-size:11px;color:#92400e}
.legend{display:flex;gap:10px;padding:8px 20px;background:#f4f5f7;border-bottom:1px solid #e2e5ea;flex-wrap:wrap}
.leg{display:flex;align-items:center;gap:5px;font-size:11px;color:#6b7280}
.leg-dot{width:10px;height:10px;border-radius:3px}
.summary{display:flex;gap:10px;padding:12px 20px;background:#f4f5f7;flex-wrap:wrap}
.sc{background:#fff;border:1px solid #e2e5ea;border-radius:8px;padding:10px 16px;cursor:pointer;border-top:3px solid transparent;min-width:110px}
.sc:hover{box-shadow:0 2px 6px rgba(0,0,0,.08)}
.sc.active{box-shadow:0 0 0 2px rgba(79,70,229,.25)}
.sc .n{font-size:22px;font-weight:700}
.sc .l{font-size:10px;color:#9ca3af;text-transform:uppercase;letter-spacing:.5px;margin-top:2px}
.sc.all{border-top-color:#6b7280}.sc.all .n{color:#374151}
.sc.crit{border-top-color:#ef4444}.sc.crit .n{color:#dc2626}
.sc.block{border-top-color:#8b5cf6}.sc.block .n{color:#7c3aed}
.sc.low{border-top-color:#f59e0b}.sc.low .n{color:#d97706}
.sc.ok{border-top-color:#22c55e}.sc.ok .n{color:#16a34a}
.wrap{padding:12px 20px 40px}
.info{font-size:11px;color:#9ca3af;margin-bottom:8px}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e2e5ea;border-radius:10px;overflow:hidden}
thead th{background:#f9fafb;border-bottom:1px solid #e2e5ea;padding:9px 10px;text-align:left;font-size:10px;font-weight:600;color:#6b7280;text-transform:uppercase;letter-spacing:.4px;white-space:nowrap;cursor:pointer;user-select:none}
thead th:hover{background:#f0f2f5}
tbody tr{border-bottom:1px solid #f0f1f4}
tbody tr:last-child{border-bottom:none}
tbody tr:hover td{background:#fafbfc}
tbody td{padding:7px 10px;vertical-align:middle}
.cat-sep td{background:#f5f6f8;color:#9ca3af;font-size:10px;font-weight:600;text-transform:uppercase;letter-spacing:1px;padding:5px 10px;border-bottom:1px solid #e2e5ea}
.td-sku{font-size:10.5px;color:#9ca3af;font-family:monospace}
.num{text-align:center;font-size:12px;color:#374151}
.av{font-weight:700;font-size:13px;padding:3px 8px;border-radius:5px;display:inline-block;min-width:32px;text-align:center}
.av-ok{background:#dcfce7;color:#15803d}.av-mid{background:#d1fae5;color:#065f46}
.av-low{background:#fef3c7;color:#92400e}.av-crit{background:#fee2e2;color:#b91c1c}
.av-block{background:#ede9fe;color:#6d28d9}
.s30{font-weight:600;font-size:12px;padding:3px 7px;border-radius:5px;display:inline-block;min-width:28px;text-align:center}
.s-fire{background:#fecaca;color:#991b1b}.s-hot{background:#fed7aa;color:#92400e}
.s-warm{background:#fef9ee;color:#a16207}.s-cool{background:#f0fdf4;color:#166534}
.s-zero{background:#f9fafb;color:#9ca3af}.s-na{background:transparent;color:#d1d5db;font-style:italic;font-size:11px;font-weight:400}
.days{font-size:12px;font-weight:500;text-align:center}
.d-crit{color:#dc2626;font-weight:700}.d-low{color:#d97706}.d-ok{color:#16a34a}.d-inf{color:#9ca3af;font-size:11px}
.badge{display:inline-block;padding:2px 7px;border-radius:12px;font-size:10px;font-weight:600}
.b-ok{background:#dcfce7;color:#15803d}.b-mid{background:#d1fae5;color:#065f46}
.b-low{background:#fef3c7;color:#92400e}.b-crit{background:#fee2e2;color:#b91c1c}
.b-block{background:#ede9fe;color:#6d28d9}
"""

JS = """
document.getElementById('dt').textContent=new Date().toLocaleString('pt-BR');
function cls(d){
  if(d.av===0&&d.tot===0)return'crit';
  if(d.av===0&&d.tot>0)return'block';
  if(d.av<=10)return'low';
  if(d.av<=20)return'mid';
  return'ok';
}
function calcDays(av,s30){if(s30===null||s30===0||av===0)return null;return Math.round(av/(s30/30));}
function soldCls(s){if(s===null)return's-na';if(s===0)return's-zero';if(s>=100)return's-fire';if(s>=30)return's-hot';if(s>=10)return's-warm';return's-cool';}
function soldIcon(s){return s>=100?'🔥':s>=30?'🌡️':s>=10?'✅':'';}
const LBCLS={ok:'b-ok',mid:'b-mid',low:'b-low',crit:'b-crit',block:'b-block'};
const LBLTX={ok:'OK',mid:'Médio',low:'Baixo',crit:'Zerado',block:'Bloqueado'};
const STORD={crit:0,block:1,low:2,mid:3,ok:4};
let activeF='all';
function fc(f,el){activeF=f;document.querySelectorAll('.sc').forEach(c=>c.classList.remove('active'));el.classList.add('active');render();}
function sortBy(k){document.getElementById('so').value=k;render();}
function render(){
  const q=document.getElementById('q').value.toLowerCase();
  const fs=document.getElementById('fs').value;
  const so=document.getElementById('so').value;
  const cnt={all:D.length,crit:0,block:0,low:0,ok:0};
  D.forEach(d=>{const c=cls(d);if(c==='crit')cnt.crit++;else if(c==='block')cnt.block++;else if(c==='low')cnt.low++;else cnt.ok++;});
  ['all','crit','block','low','ok'].forEach(k=>{const el=document.getElementById('n-'+k);if(el)el.textContent=cnt[k];});
  let data=D.filter(d=>{
    const c=cls(d);
    const mq=!q||d.sku.toLowerCase().includes(q)||d.cat.toLowerCase().includes(q);
    const mfs=fs==='all'?true:fs==='crit'?c==='crit':fs==='block'?c==='block':fs==='low'?c==='low':(c==='ok'||c==='mid');
    const mfc=activeF==='all'?true:activeF==='crit'?c==='crit':activeF==='block'?c==='block':activeF==='low'?c==='low':(c==='ok'||c==='mid');
    return mq&&mfs&&mfc;
  });
  if(so==='urgency')data.sort((a,b)=>STORD[cls(a)]-STORD[cls(b)]||a.sku.localeCompare(b.sku));
  else if(so==='av_asc')data.sort((a,b)=>a.av-b.av);
  else if(so==='sold_desc')data.sort((a,b)=>(b.s30??-1)-(a.s30??-1));
  else if(so==='days_asc')data.sort((a,b)=>{const da=calcDays(a.av,a.s30),db=calcDays(b.av,b.s30);if(da===null&&db===null)return 0;if(da===null)return 1;if(db===null)return -1;return da-db;});
  else if(so==='days_tot_asc')data.sort((a,b)=>{const da=calcDays(a.tot,a.s30),db=calcDays(b.tot,b.s30);if(da===null&&db===null)return 0;if(da===null)return 1;if(db===null)return -1;return da-db;});
  else if(so==='shipped')data.sort((a,b)=>b.sh-a.sh);
  else if(so==='tot')data.sort((a,b)=>b.tot-a.tot);
  else data.sort((a,b)=>a.cat.localeCompare(b.cat)||a.sku.localeCompare(b.sku));
  document.getElementById('info').textContent=`${data.length} SKU${data.length!==1?'s':''} exibido${data.length!==1?'s':''}`;
  const tbody=document.getElementById('tbody');
  if(!data.length){tbody.innerHTML='<tr><td colspan="9" style="text-align:center;padding:32px;color:#9ca3af">Nenhum resultado.</td></tr>';return;}
  let rows='',lastCat=null;
  data.forEach(d=>{
    const c=cls(d);
    if(so==='cat'&&d.cat!==lastCat){rows+=`<tr class="cat-sep"><td colspan="9">${d.cat}</td></tr>`;lastCat=d.cat;}
    const dv=calcDays(d.av,d.s30);
    const dvt=calcDays(d.tot,d.s30);
    const avH=`<span class="av av-${c}">${d.av}</span>`;
    const shH=d.sh>0?`<span style="color:#7c3aed;font-weight:600">${d.sh}</span>`:`<span style="color:#d1d5db">—</span>`;
    const s3H=d.s30===null?`<span class="s30 s-na">?</span>`:`<span class="s30 ${soldCls(d.s30)}">${soldIcon(d.s30)}${d.s30}</span>`;
    const fmtDays=(av,dv)=>{
      if(av===0)return`<span class="days d-crit">0d ⚠️</span>`;
      if(dv===null)return`<span class="days d-inf">∞</span>`;
      if(dv<=7)return`<span class="days d-crit">${dv}d ⚠️</span>`;
      if(dv<=20)return`<span class="days d-low">${dv}d</span>`;
      return`<span class="days d-ok">${dv}d</span>`;
    };
    rows+=`<tr>
      <td class="td-sku">${d.sku}</td>
      <td style="font-size:11px;color:#9ca3af">${d.cat}</td>
      <td style="text-align:center">${avH}</td>
      <td style="text-align:center">${shH}</td>
      <td style="text-align:center">${s3H}</td>
      <td style="text-align:center">${fmtDays(d.av,dv)}</td>
      <td style="text-align:center">${fmtDays(d.tot,dvt)}</td>
      <td><span class="badge ${LBCLS[c]}">${LBLTX[c]}</span></td>
      <td class="num">${d.tot}</td>
    </tr>`;
  });
  tbody.innerHTML=rows;
}
document.getElementById('sumbar').innerHTML=`
  <div class="sc all active" onclick="fc('all',this)"><div class="n" id="n-all">0</div><div class="l">Total SKUs</div></div>
  <div class="sc crit" onclick="fc('crit',this)"><div class="n" id="n-crit">0</div><div class="l">Zerados</div></div>
  <div class="sc block" onclick="fc('block',this)"><div class="n" id="n-block">0</div><div class="l">Bloqueados</div></div>
  <div class="sc low" onclick="fc('low',this)"><div class="n" id="n-low">0</div><div class="l">Estoque Baixo</div></div>
  <div class="sc ok" onclick="fc('ok',this)"><div class="n" id="n-ok">0</div><div class="l">Saudáveis</div></div>`;
render();
"""

def gerar_html(dados, gerado_em):
    # Monta o array JS com os dados
    linhas_js = []
    for d in sorted(dados, key=lambda x: (get_cat(x["sku"]), x["sku"])):
        s30 = f"{d['s30']}" if d["s30"] is not None else "null"
        linhas_js.append(
            f'  {{sku:"{d["sku"]}",cat:"{get_cat(d["sku"])}",av:{d["av"]},tot:{d["tot"]},sh:{d["sh"]},s30:{s30}}}'
        )
    dados_js = "const D=[\n" + ",\n".join(linhas_js) + "\n];"

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Estoque FBA — Rubber Fit</title>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>{CSS}</style>
</head>
<body>
<div class="topbar">
  <div><h1>📦 Estoque FBA — Rubber Fit</h1><p>Amazon Seller Central · Santhom Comercio · Gerado em: {gerado_em}</p></div>
  <div class="controls">
    <input id="q" type="text" placeholder="Buscar SKU ou categoria…" oninput="render()">
    <select id="fs" onchange="render()">
      <option value="all">Todos</option>
      <option value="crit">Zerados</option>
      <option value="block">Bloqueados</option>
      <option value="low">Baixo (1–10)</option>
      <option value="ok">Saudáveis (11+)</option>
    </select>
    <select id="so" onchange="render()">
      <option value="cat">Por categoria</option>
      <option value="urgency">Por urgência</option>
      <option value="sold_desc">Mais vendidos</option>
      <option value="days_asc">Menos dias cob. (disp.)</option>
      <option value="days_tot_asc">Menos dias cob. (total)</option>
      <option value="av_asc">Disponível ↑</option>
      <option value="shipped">A caminho ↓</option>
    </select>
  </div>
</div>
<div class="fonte">
  ℹ️ <strong>Estoque</strong>: afn_fulfillable_quantity (Disp.) · afn_total_quantity (Total FBA) · afn_inbound_shipped_quantity (A Caminho).
  &nbsp;|&nbsp; <strong>Vendas 30d</strong>: units_shipped_t30. Células com <strong>?</strong> = cruzamento ambíguo (preço compartilhado).
</div>
<div class="legend">
  <div class="leg"><div class="leg-dot" style="background:#dcfce7;border:1px solid #86efac"></div>OK 21+</div>
  <div class="leg"><div class="leg-dot" style="background:#d1fae5;border:1px solid #6ee7b7"></div>Médio 11–20</div>
  <div class="leg"><div class="leg-dot" style="background:#fef3c7;border:1px solid #fcd34d"></div>Baixo 1–10</div>
  <div class="leg"><div class="leg-dot" style="background:#fee2e2;border:1px solid #fca5a5"></div>Zerado</div>
  <div class="leg"><div class="leg-dot" style="background:#ede9fe;border:1px solid #c4b5fd"></div>Bloqueado</div>
  <span style="margin-left:8px;font-size:11px;color:#9ca3af">🔥≥100 &nbsp;🌡️≥30 &nbsp;✅≥10 vendas/30d</span>
</div>
<div class="summary" id="sumbar"></div>
<div class="wrap">
  <div class="info" id="info"></div>
  <table>
    <thead><tr>
      <th onclick="sortBy('sku')">SKU</th>
      <th onclick="sortBy('cat')">Cat.</th>
      <th onclick="sortBy('av_asc')" title="Vendável agora">Disp.</th>
      <th onclick="sortBy('shipped')" title="Enviado com tracking, ainda não chegou">A Caminho 🚚</th>
      <th onclick="sortBy('sold_desc')" title="Unidades expedidas nos últimos 30 dias">Vend. 30d</th>
      <th onclick="sortBy('days_asc')" title="Disponível ÷ (Vendas30d ÷ 30)">Dias Cob. (Disp.)</th>
      <th onclick="sortBy('days_tot_asc')" title="Total FBA ÷ (Vendas30d ÷ 30)">Dias Cob. (Total FBA)</th>
      <th>Status</th>
      <th onclick="sortBy('tot')" title="Tudo no FBA incluindo bloqueados">Total FBA</th>
    </tr></thead>
    <tbody id="tbody"></tbody>
  </table>
</div>
<script>
{dados_js}
{JS}
</script>
</body>
</html>"""


# ─── Endpoints ───────────────────────────────────────────────────────────────
@app.route("/relatorio")
def relatorio():
    """
    Chamado pelo Make a cada 4 dias.
    Retorna o HTML do relatório atualizado.
    Query param obrigatório: ?token=SEU_TOKEN
    """
    from flask import request
    token = request.args.get("token", "")
    if token != SECRET_TOKEN:
        return Response("Não autorizado.", status=401)

    try:
        estoque = buscar_estoque()
        vendas  = buscar_vendas()
        dados   = cruzar_dados(estoque, vendas)
        gerado_em = datetime.now().strftime("%d/%m/%Y %H:%M")
        html = gerar_html(dados, gerado_em)
        return Response(html, mimetype="text/html; charset=utf-8")
    except Exception as e:
        return Response(f"Erro ao gerar relatório: {e}", status=500)


@app.route("/health")
def health():
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
