from flask import Flask, request, jsonify, session, render_template_string
import chess, random, os

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key')

VAL = {chess.PAWN:100, chess.KNIGHT:320, chess.BISHOP:330, chess.ROOK:500, chess.QUEEN:900, chess.KING:20000}
SYM = {'P':'♙','N':'♘','B':'♗','R':'♖','Q':'♕','K':'♔','p':'♟','n':'♞','b':'♝','r':'♜','q':'♛','k':'♚'}
PROMO = {'q':chess.QUEEN,'r':chess.ROOK,'b':chess.BISHOP,'n':chess.KNIGHT}

HTML = r'''
<!doctype html><html lang="ru"><head><meta charset="utf-8"><title>Chess Flask</title><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}body{margin:0;background:#222;color:#eee;font-family:Arial,sans-serif}header{height:62px;background:#181818;display:flex;align-items:center;justify-content:space-between;padding:0 18px;border-bottom:1px solid #444}h1{margin:0}button{background:#4b4b4b;color:#eee;border:1px solid #777;border-radius:10px;padding:11px 14px;font-size:16px;cursor:pointer}button:hover{background:#666}main{height:calc(100vh - 62px);display:grid;grid-template-columns:minmax(360px,1fr)320px}#boardWrap{display:flex;align-items:center;justify-content:center;padding:12px}#board{width:min(calc(100vw - 360px),calc(100vh - 90px));height:min(calc(100vw - 360px),calc(100vh - 90px));min-width:340px;min-height:340px;display:grid;grid-template-columns:repeat(8,1fr);grid-template-rows:repeat(8,1fr);border:4px solid #111;user-select:none}.sq{display:flex;align-items:center;justify-content:center;font-size:clamp(30px,7vmin,72px);position:relative}.l{background:#eeeecc}.d{background:#769656}.sel{background:#f6f669!important}.last{background:#bacb44!important}.check{background:#d65050!important}.legal:after{content:"";width:22%;height:22%;border-radius:50%;background:rgba(0,0,0,.45);position:absolute}.piece{color:#111;text-shadow:0 1px 0 rgba(255,255,255,.25)}#panel{background:#2e2e2e;border-left:1px solid #444;padding:16px;overflow:auto}#status{color:#ffdd79;line-height:1.35}.info{line-height:1.75;margin:12px 0}.buttons{display:grid;gap:10px;margin:14px 0}input{width:100%;background:#1d1d1d;color:#eee;border:1px solid #777;border-radius:8px;padding:10px;font-size:16px}label{color:#bbb;display:grid;gap:6px;margin:10px 0}#moves{color:#bbb;line-height:1.5}.modal{position:fixed;inset:0;background:rgba(0,0,0,.68);display:none;align-items:center;justify-content:center;z-index:10}.show{display:flex}.box{width:min(470px,calc(100vw - 24px));background:#303030;border:2px solid #777;border-radius:18px;padding:24px;display:grid;gap:14px;text-align:center}.box h2{margin:0}.box p{margin:0;color:#bbb}.promo{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}.promo button{min-height:88px;font-size:16px}.big{font-size:40px;display:block}@media(max-width:850px){main{grid-template-columns:1fr;height:auto}#board{width:min(96vw,78vh);height:min(96vw,78vh)}#panel{border-left:0;border-top:1px solid #444}}
</style></head><body>
<header><h1>CHESS ELO</h1><button onclick="openMenu()">☰ Меню</button></header>
<main><section id="boardWrap"><div id="board"></div></section><aside id="panel"><h2>Статус</h2><p id="status">Выбери режим игры.</p><div class="info"><div>Режим: <b id="modeText">—</b></div><div>ELO бота: <b id="eloText">800</b></div><div>Ход: <b id="turnText">—</b></div></div><div class="buttons"><button onclick="newGame(mode)">Новая игра</button><button onclick="undoMove()">Отменить ход</button></div><label>ELO бота 1–2900<input id="eloInput" type="number" min="1" max="2900" value="800"></label><button onclick="setElo()">Поставить ELO</button><h3>Ходы</h3><ol id="moves"></ol></aside></main>
<div id="start" class="modal show"><div class="box"><h2>Выбери режим</h2><p>Без имён. Просто шахматы.</p><button onclick="newGame('bot')">Играть с ботом</button><button onclick="newGame('two')">2 игрока на одном ПК</button><label>ELO бота<input id="startElo" type="number" min="1" max="2900" value="800"></label></div></div>
<div id="menu" class="modal"><div class="box"><h2>Меню</h2><button onclick="closeMenu()">Продолжить</button><button onclick="newGame('bot')">Новая игра с ботом</button><button onclick="newGame('two')">Новая игра: 2 игрока</button><button onclick="showStart()">В стартовое меню</button></div></div>
<div id="promo" class="modal"><div class="box"><h2>Пешка дошла до края</h2><p>Выбери фигуру. Пешка и король запрещены.</p><div class="promo"><button onclick="finishPromotion('q')"><span class="big">♕</span>Ферзь</button><button onclick="finishPromotion('r')"><span class="big">♖</span>Ладья</button><button onclick="finishPromotion('b')"><span class="big">♗</span>Слон</button><button onclick="finishPromotion('n')"><span class="big">♘</span>Конь</button></div></div></div>
<script>
let game=null,selected=null,legalTargets=[],pendingPromotion=null,lastMove=null,mode='bot';
const board=document.getElementById('board'),statusEl=document.getElementById('status'),modeText=document.getElementById('modeText'),eloText=document.getElementById('eloText'),turnText=document.getElementById('turnText'),movesEl=document.getElementById('moves');
function sh(id){document.getElementById(id).classList.add('show')}function hi(id){document.getElementById(id).classList.remove('show')}function openMenu(){hi('start');sh('menu')}function closeMenu(){hi('menu')}function showStart(){hi('menu');sh('start')}
function sqName(f,r){return 'abcdefgh'[f]+(8-r)}function color(f,r){return(f+r)%2===0?'l':'d'}
function isPromo(from,to){let p=game?.squares[from];if(!p||p.type!==1)return false;let rank=Number(to[1]);return rank===1||rank===8}
function kingCheck(){if(!game?.is_check)return null;let k=game.turn==='white'?'♔':'♚';for(let s in game.squares)if(game.squares[s].symbol===k)return s;return null}
function render(){if(!game)return;board.innerHTML='';let legalTo=new Set(legalTargets.map(m=>m.to)),ks=kingCheck();for(let r=0;r<8;r++)for(let f=0;f<8;f++){let s=sqName(f,r),d=document.createElement('div');d.className='sq '+color(f,r);if(selected===s)d.classList.add('sel');if(lastMove&&(lastMove.from===s||lastMove.to===s))d.classList.add('last');if(legalTo.has(s))d.classList.add('legal');if(ks===s)d.classList.add('check');let p=game.squares[s];if(p){let sp=document.createElement('span');sp.className='piece';sp.textContent=p.symbol;d.appendChild(sp)}d.onclick=()=>clickSquare(s);board.appendChild(d)}modeText.textContent=mode==='bot'?'С ботом':'2 игрока';eloText.textContent=document.getElementById('eloInput').value||'800';turnText.textContent=game.turn==='white'?'Белые':'Чёрные';if(game.status!=='playing'){statusEl.textContent=game.status==='checkmate'?'Мат. Победили '+(game.winner==='white'?'белые':'чёрные')+'.':'Ничья: '+game.reason}else if(game.is_check){statusEl.textContent='Шах! Ходят '+(game.turn==='white'?'белые.':'чёрные.')}else statusEl.textContent='Ходят '+(game.turn==='white'?'белые.':'чёрные.');movesEl.innerHTML='';game.move_stack.forEach(m=>{let li=document.createElement('li');li.textContent=m;movesEl.appendChild(li)})}
function clickSquare(s){if(!game||game.status!=='playing')return;if(!selected){let p=game.squares[s];if(!p)return;if((game.turn==='white'&&p.color!=='white')||(game.turn==='black'&&p.color!=='black'))return;selected=s;legalTargets=game.legal.filter(m=>m.from===s);render();return}let own=game.squares[s];if(own&&((game.turn==='white'&&own.color==='white')||(game.turn==='black'&&own.color==='black'))){selected=s;legalTargets=game.legal.filter(m=>m.from===s);render();return}let ok=legalTargets.filter(m=>m.to===s);if(ok.length===0){selected=null;legalTargets=[];render();return}if(isPromo(selected,s)){pendingPromotion={from:selected,to:s};sh('promo');return}sendMove(selected,s,null)}
async function sendMove(from,to,promotion){let res=await fetch('/api/move',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({from,to,promotion})});let data=await res.json();if(!data.ok){statusEl.textContent=data.error||'Ошибка';selected=null;legalTargets=[];render();return}selected=null;legalTargets=[];pendingPromotion=null;hi('promo');lastMove=data.bot_move?{from:data.bot_move.slice(0,2),to:data.bot_move.slice(2,4)}:{from,to};game=data.board;render()}
function finishPromotion(p){if(!pendingPromotion)return;sendMove(pendingPromotion.from,pendingPromotion.to,p)}
async function newGame(m){mode=m;let elo=Number(document.getElementById('startElo').value||document.getElementById('eloInput').value||800);document.getElementById('eloInput').value=elo;let res=await fetch('/api/new',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({mode:m,elo})});let data=await res.json();game=data.board;selected=null;legalTargets=[];pendingPromotion=null;lastMove=null;hi('start');hi('menu');hi('promo');render()}
async function undoMove(){let res=await fetch('/api/undo',{method:'POST'});let data=await res.json();if(data.ok){game=data.board;selected=null;legalTargets=[];lastMove=null;render()}}
async function setElo(){let elo=Number(document.getElementById('eloInput').value||800);elo=Math.max(1,Math.min(2900,elo));document.getElementById('eloInput').value=elo;document.getElementById('startElo').value=elo;let res=await fetch('/api/elo',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({elo})});let data=await res.json();if(data.ok){eloText.textContent=data.elo;statusEl.textContent='ELO бота изменён: '+data.elo}}
document.addEventListener('keydown',e=>{if(e.key==='Escape')openMenu();let k=e.key.toLowerCase();if(pendingPromotion&&['q','r','b','n'].includes(k))finishPromotion(k)})
</script></body></html>
'''

def board():
    fen=session.get('fen')
    if fen: return chess.Board(fen)
    b=chess.Board(); session['fen']=b.fen(); return b

def save(b): session['fen']=b.fen()

def data(b):
    sqs={}
    for sq,p in b.piece_map().items(): sqs[chess.square_name(sq)]={'symbol':SYM[p.symbol()],'color':'white' if p.color else 'black','type':p.piece_type}
    legal=[{'uci':m.uci(),'from':chess.square_name(m.from_square),'to':chess.square_name(m.to_square),'promotion':m.promotion} for m in b.legal_moves]
    status='playing'; winner=None; reason=''
    if b.is_checkmate(): status='checkmate'; winner='black' if b.turn==chess.WHITE else 'white'; reason='Мат'
    elif b.is_stalemate(): status='draw'; reason='Пат'
    elif b.is_insufficient_material(): status='draw'; reason='Недостаточно материала'
    elif b.is_seventyfive_moves(): status='draw'; reason='Правило 75 ходов'
    elif b.is_fivefold_repetition(): status='draw'; reason='Повторение позиции'
    return {'fen':b.fen(),'turn':'white' if b.turn else 'black','squares':sqs,'legal':legal,'is_check':b.is_check(),'status':status,'winner':winner,'reason':reason,'move_stack':[m.uci() for m in b.move_stack]}

def eval_board(b):
    if b.is_checkmate(): return -99999 if b.turn==chess.WHITE else 99999
    if b.is_stalemate() or b.is_insufficient_material(): return 0
    score=0
    for sq,p in b.piece_map().items():
        v=VAL[p.piece_type]; score += v if p.color else -v
        f=chess.square_file(sq); r=chess.square_rank(sq); cb=int(10-abs(3.5-f)*2-abs(3.5-r)*2)
        score += cb if p.color else -cb
        if p.piece_type==chess.PAWN: score += r*6 if p.color else -(7-r)*6
    return score

def order(b,m):
    s=0
    if b.is_capture(m):
        v=b.piece_at(m.to_square)
        if v: s+=VAL[v.piece_type]
    if b.gives_check(m): s+=50
    if m.promotion: s+=VAL.get(m.promotion,0)
    return s

def negamax(b,depth,alpha,beta):
    if b.is_checkmate(): return -100000
    if b.is_stalemate() or b.is_insufficient_material(): return 0
    if depth<=0:
        sc=eval_board(b); return sc if b.turn==chess.WHITE else -sc
    best=-10**9; moves=list(b.legal_moves); moves.sort(key=lambda m:order(b,m), reverse=True)
    for m in moves:
        b.push(m); sc=-negamax(b,depth-1,-beta,-alpha); b.pop()
        best=max(best,sc); alpha=max(alpha,sc)
        if alpha>=beta: break
    return best

def noisy(b,noise,blunder):
    moves=list(b.legal_moves)
    if random.random()<blunder: return random.choice(moves)
    scored=[]
    for m in moves:
        b.push(m); sc=eval_board(b); b.pop()
        if b.turn==chess.BLACK: sc=-sc
        scored.append((sc+random.randint(-noise,noise),m))
    return max(scored,key=lambda x:x[0])[1]

def search(b,depth,noise,blunder):
    moves=list(b.legal_moves)
    if random.random()<blunder: return random.choice(moves)
    moves.sort(key=lambda m:order(b,m), reverse=True); best=-10**9; bests=[]
    for m in moves:
        b.push(m); sc=-negamax(b,depth-1,-10**9,10**9); b.pop(); sc+=random.randint(-noise,noise)
        if sc>best: best=sc; bests=[m]
        elif sc==best: bests.append(m)
    return random.choice(bests)

def bot(b,elo):
    moves=list(b.legal_moves)
    if not moves: return None
    elo=max(1,min(2900,int(elo)))
    if elo<=400: return random.choice(moves)
    if elo<=900: return noisy(b,600,.35)
    if elo<=1300: return noisy(b,350,.18)
    if elo<=1700: return search(b,1,160,.08)
    if elo<=2200: return search(b,2,70,.03)
    return search(b,3,20,.01)

@app.route('/')
def index(): return render_template_string(HTML)

@app.post('/api/new')
def api_new():
    req=request.get_json(force=True); b=chess.Board(); session['mode']=req.get('mode','bot'); session['elo']=max(1,min(2900,int(req.get('elo',800)))); save(b)
    return jsonify(ok=True, board=data(b), mode=session['mode'], elo=session['elo'])

@app.get('/api/state')
def api_state():
    b=board(); return jsonify(ok=True, board=data(b), mode=session.get('mode','bot'), elo=session.get('elo',800))

@app.post('/api/move')
def api_move():
    req=request.get_json(force=True); b=board(); fr=req.get('from'); to=req.get('to'); pr=req.get('promotion')
    try: fs=chess.parse_square(fr); ts=chess.parse_square(to)
    except Exception: return jsonify(ok=False,error='Неверная клетка'),400
    move=chess.Move(fs,ts,promotion=PROMO.get(pr.lower()) if pr else None)
    if move not in b.legal_moves: return jsonify(ok=False,error='Так ходить нельзя'),400
    b.push(move); bot_uci=None
    if session.get('mode','bot')=='bot' and not b.is_game_over() and b.turn==chess.BLACK:
        bm=bot(b,int(session.get('elo',800)))
        if bm: b.push(bm); bot_uci=bm.uci()
    save(b); return jsonify(ok=True, board=data(b), bot_move=bot_uci)

@app.post('/api/undo')
def api_undo():
    b=board(); mode=session.get('mode','bot')
    if len(b.move_stack)>=1: b.pop()
    if mode=='bot' and len(b.move_stack)>=1 and b.turn==chess.BLACK: b.pop()
    save(b); return jsonify(ok=True, board=data(b))

@app.post('/api/elo')
def api_elo():
    req=request.get_json(force=True); session['elo']=max(1,min(2900,int(req.get('elo',800))))
    return jsonify(ok=True, elo=session['elo'])

if __name__=='__main__':
    app.run(debug=True)
