// offline: scoring sanity + mock-Panorama tick. Run: node test/test_draft.js
const fs=require("fs"),path=require("path");
const src=fs.readFileSync(path.join(__dirname,"../mod/D2PT Draft/files_uncompiled/panorama/scripts/d2pt_draft.js"),"utf8"); // built by gen_draft.py
const log=[],urls=[];let sched=[];
class P{constructor(t,par,id){this.paneltype=t;this.id=id||"";this.kids=[];this.cls=new Set();this.par=par;this.style={};this.heroid=0;this.actuallayoutwidth=100;if(par)par.kids.push(this)}
 Children(){return this.kids}AddClass(c){this.cls.add(c)}BHasClass(c){return this.cls.has(c)}SetHasClass(c,v){v?this.cls.add(c):this.cls.delete(c)}
 FindChildrenWithClassTraverse(c){return []}FindChildTraverse(id){for(const k of this.kids){if(k.id===id)return k;const r=k.FindChildTraverse(id);if(r)return r}return null}
 SetPanelEvent(){}RemoveClass(c){this.cls.delete(c)}RemoveAndDeleteChildren(){this.kids=[]}IsValid(){return true}DeleteAsync(){if(this.par)this.par.kids=this.par.kids.filter(k=>k!==this)}SetImage(u){const num=v=>{this.contentwidth=v%100+1;this.contentheight=Math.floor(v/100)+1};urls.push(u);if(u.includes("style.png"))num(431);if(u.includes("team.png"))num(5);if(u.includes("live.png"))num(u.length+(u.includes(",84,")?1:0));if(u.includes("who.png"))num(500);if(u.includes("prior.png")){const q=global.PAST[+/i=(\d+)/.exec(u)[1]];num(q?q[+/k=(\d)/.exec(u)[1]]:9999)}if(u.includes("pool.png")){const i=+/i=(\d+)/.exec(u)[1];num([2,41*51+20,70*61+45,18*51+4,25*61+10][i])}}set text(v){this._t=v}get text(){return this._t}}
P.prototype.GetPositionWithinWindow=function(){const r=this.par.par,i=r.kids.indexOf(this.par);return{x:(r.id==="DireTeamPlayers"?1100:220)+124*i,y:0}};
const ctx=new P("DOTAHudPreGame",null,"");ctx.actuallayoutwidth=1920;
const hp=new P("Panel",ctx,"HeroPickScreen");
function team(id,heroes,local){const r=new P("Panel",ctx,id);heroes.forEach((h,i)=>{const s=new P("DOTAHudHeroPickingPlayer",r,"");if(i===local)s.AddClass("IsLocalPlayer");const im=new P("DOTAHeroImage",s,"HeroImage");im.heroid=h});new P("Panel",r,"")}
team("RadiantTeamPlayers",[50,0,0,0,0],0);team("DireTeamPlayers",[2,8,0,0,0],-1);
new P("Panel",ctx,"D2PTDraft");
global.$={Msg:x=>log.push(x),GetContextPanel:()=>ctx,CreatePanel:(t,par,id)=>new P(t,par,id),Schedule:(t,f)=>{if(t===0)f()}};      // 0 = opNum looks at a picture for the second time
global.Game={GetLocalPlayerInfo:()=>({player_team_id:2})};global.Players={};const shared={};global.GameUI={CustomUIConfig:()=>shared};
eval(src+";drTick(true);global.DR=DR;global.drTick=drTick;global.drPastBySlot=drPastBySlot;global.opNum=opNum;global.drSlotsOnly=drSlotsOnly;");
console.log(log.filter(l=>l.includes("pos=")||l.includes("error")).join("\n"));console.log("log lines:",log.length);
const rows=ctx.FindChildTraverse("D2PTDraftRows").kids;console.log("rows rendered:",rows.length,"visible:",ctx.FindChildTraverse("D2PTDraft").BHasClass("Show"));
// real draft from the 2026-12-18 dump: I am on DIRE (IsLocalPlayerPawn, Safe Lane), HasLaneSelection only on my team
function team2(id,heroes,opts){const r=ctx.FindChildTraverse(id);r.kids.length=0;heroes.forEach((h,i)=>{const s=new P("DOTAHudHeroPickingPlayer",r,"");(opts[i]||[]).forEach(c=>s.AddClass(c));const im=new P("DOTAHeroImage",s,"HeroImage");im.heroid=h});new P("Panel",r,"")}
team2("RadiantTeamPlayers",[84,62,48,22,17],{});
team2("DireTeamPlayers",[150,41,25,104,40],{0:["HasLaneSelection","LaneSelection__HardSupport"],1:["HasLaneSelection","IsLocalPlayerPawn","LaneSelection__SafeLane"],2:["HasLaneSelection","LaneSelection__MidLane"],3:["HasLaneSelection","LaneSelection__OffLane"],4:["HasLaneSelection","LaneSelection__Support"]});
global.Game={GetLocalPlayerInfo:()=>({player_team_id:2})}; // wrong on purpose
log.length=0;DR.auto=true;DR.pos=0;DR.lastKey="";drTick(true);
console.log(log.filter(l=>l.includes("pos=")).join("\n"),"\n(expect role=1 pos=1 enemies=84,62,48,22,17 allies=150,25,104,40)");

const assert=require("assert"),box=ctx.FindChildTraverse("D2PTDraft");
assert(box.BHasClass("OPT4")&&box.BHasClass("OPA3")&&box.BHasClass("OPC0"),"style classes "+[...box.cls]);
DR.lastKey="";drTick(true);
const own=ctx.FindChildTraverse("D2PTOwn").kids;const adv=own.map(r=>parseFloat(r.kids[1].text));assert.equal(own.length,2);assert(own.every(r=>/^[+-]?\d+\.\d$/.test(r.kids[1].text))&&adv[0]>=adv[1],"own heroes by this draft "+adv);assert(own.some(r=>r.kids[2].text==="70% · 20"));assert(!own.some(r=>[84,62,48,22,17,150,25,104,40].includes(r.kids[0].heroid)));
const cells=ctx.FindChildTraverse("D2PTTeamE").kids.filter(k=>k.BHasClass("D2PTTeamCell"));assert.equal(cells.length,5);cells.forEach(c=>assert.equal(c.kids.length,2));
const slots=ctx.FindChildTraverse("RadiantTeamPlayers").kids.slice(0,5);slots.forEach(s=>assert.equal(s.kids.filter(k=>k.id==="D2PTSlotBox").length,1));
assert.equal(ctx.FindChildTraverse("DireTeamPlayers").kids.filter(s=>s.FindChildTraverse("D2PTSlotRole")).length,0);
assert(urls.some(u=>u.includes(":27120/role.png?pos=1")));assert(!log.some(l=>/steamid|7656119/i.test(l)));assert(!log.some(l=>l.includes("tick error")),log.filter(l=>l.includes("error")).join());
const line=log.filter(l=>l.includes("eroles=")).pop();const er=/eroles=([\d:,/]+)/.exec(line)[1].split(",").map(x=>parseInt(x));console.log(line);assert.equal(er.length,5);
const sure=/eroles=([\d:,/]+)/.exec(line)[1].split(",").map(x=>+x.split(":")[1]>=70);slots.forEach((s,i)=>assert.equal(s.FindChildTraverse("D2PTSlotRole").kids.length,sure[i]?1:2));   // two icons when unsure

// three picked: both empty slots show the two roles left; two picked: nothing yet
team2("RadiantTeamPlayers",[84,62,48,0,0],{});DR.lastKey="";drTick(true);
const icons=()=>ctx.FindChildTraverse("RadiantTeamPlayers").kids.slice(0,5).map(s=>{const b=s.FindChildTraverse("D2PTSlotRole");return b?(b.BHasClass("Free")?"free":"hero")+b.kids.length:""}).join();
assert(/^hero\d,hero\d,hero\d,free2,free2$/.test(icons()),icons());
team2("RadiantTeamPlayers",[84,62,0,0,0],{});DR.lastKey="";drTick(true);assert(/,,$/.test(icons()),icons());

// roles from the enemies' past games: shown before the first pick, only for players with a public history, and they follow the picks
global.PAST=[[7205,1003],null,[208,372],null,[410,2060]];      // slot 0 carry, 2 support, 4 support/hard; 1 and 3 hidden
const steam=i=>"7656119800000000"+i;let picked={},order=[0,1,2,3,4];
Game.GetAllPlayerIDs=()=>[5,6,7,8,9,0,1,2,3,4];Game.GetPlayerInfo=id=>({player_id:id,player_team_id:id<5?2:3,player_steamid:steam(id),player_selected_hero_id:picked[id]||0});
const draft=h=>{team2("RadiantTeamPlayers",h,{});DR.lastKey="";DR.tickN=0;drTick(true);};
const src5=()=>ctx.FindChildTraverse("RadiantTeamPlayers").kids.slice(0,5).map(s=>{const b=s.FindChildTraverse("D2PTSlotRole");return b?b.kids.length:0}).join("");
DR.foes=null;DR.foeTry=0;DR.logged={};draft([0,0,0,0,0]);draft([0,0,0,0,0]);
assert(urls.some(u=>u.includes("team.png?a="+[0,1,2,3,4].map(steam).join(","))),"my team is Dire, so Radiant players are asked");
assert(/^[12]0[12]0[12]$/.test(src5()),"before the picks "+src5());assert.equal(DR.foes.past[0][0],72);
const by=drPastBySlot([0,0,0,0,0]);assert.deepEqual(by[0],DR.foes.past[0]);
picked={3:84};const sw=drPastBySlot([84,0,0,0,0]);assert.equal(sw[0],DR.foes.past[3]);assert.equal(sw[3],DR.foes.past[0]);assert.equal(sw[2],DR.foes.past[2]);   // the hero shows that slot 0 is player 3
picked={0:84};draft([84,0,0,0,0]);assert(/^[12]0[12]0[12]$/.test(src5()),src5());
Game.GetPlayerInfo=id=>({player_id:id,player_team_id:id<5?2:3,player_steamid:"0"});DR.foes=null;DR.foeTry=0;draft([0,0,0,0,0]);assert.equal(DR.foes,null);assert.equal(src5(),"00000");
// hidden while picking, open afterwards: asked again in the strategy screen
DR.foeTry=180;DR.lastSlots="";Game.GetPlayerInfo=id=>({player_id:id,player_team_id:id<5?2:3,player_steamid:steam(id),player_selected_hero_id:[84,62,48,22,17][id]||0});
team2("RadiantTeamPlayers",[84,62,48,22,17],{});drSlotsOnly();assert(DR.foes&&DR.foes.past[0][0]===72,"after the pick");assert(log.some(l=>l.includes("after the pick: enemy players=5 with an account=5")));
assert(!log.some(l=>/7656119/.test(l)),"no ids in the log");assert(!log.some(l=>l.includes("error")),log.filter(l=>l.includes("error")).join());

{let at=0,cb=null,steps=[[0,0],[17.9,0.3],[18,1],[18,1]];const cp=$.CreatePanel,sc=$.Schedule;       // a half-loaded picture is not a number
$.CreatePanel=(t,par,id)=>{const o=new P(t,par,id);o.SetImage=()=>{};Object.defineProperty(o,"contentwidth",{get:()=>steps[at][0]});Object.defineProperty(o,"contentheight",{get:()=>steps[at][1]});return o};
$.Schedule=(t,f)=>{at++;f()};opNum("x.png",ctx,v=>cb=v);assert.equal(cb,17);$.CreatePanel=cp;$.Schedule=sc;}
console.log("draft ok");
// all ten players: every known account goes to the service, once seen it is kept, each place gets the card of its own player
{ const acc=i=>"7656119800000000"+i,pl=[...Array(10).keys()].map(i=>({player_id:i,player_team_id:i<5?2:3,player_steamid:i===3?"0":acc(i),player_selected_hero_id:0}));
global.Game={GetLocalPlayerInfo:()=>({player_team_id:3}),GetAllPlayerIDs:()=>pl.map(p=>p.player_id),GetPlayerInfo:i=>pl[i]};let clicked="";shared.opGem={show:w=>{clicked=w}};
P.prototype.SetPanelEvent=function(e,f){this[e]=f};
team2("RadiantTeamPlayers",[0,0,0,0,0],{});team2("DireTeamPlayers",[0,0,0,0,0],{1:["IsLocalPlayerPawn"]});DR.ten=null;urls.length=0;drTick(true);drTick(true);
const sent=urls.filter(u=>/live\.png\?a=/.test(u));assert.equal(sent.length,1,"told once "+sent);assert(sent[0].includes([0,1,2].map(acc).join()+",0,"+acc(4))&&/&m=0/.test(sent[0]),sent[0]);
const ten=ctx.FindChildTraverse("D2PTTen");assert(ten.BHasClass("Show")&&ten.kids.length===10,"ten cards "+ten.kids.length);ten.kids[0].onactivate();assert.equal(clicked,"w0");ten.kids[6].onactivate();assert.equal(clicked,"w6");
pl[0].player_steamid="0";pl[3].player_steamid=acc(3);pl[7].player_selected_hero_id=84;urls.length=0;team2("DireTeamPlayers",[84,0,0,0,0],{});drTick(true);const s2=urls.find(u=>/live\.png\?a=/.test(u));
assert(s2.includes([0,1,2,3,4].map(acc).join())&&s2.includes("&h=0,0,0,0,0,0,0,84,0,0"),s2);assert(urls.some(u=>/who\.png\?i=7/.test(u)),"the picked hero shows who sits there");assert(!log.some(l=>/7656119/.test(l)),"no accounts in the log");assert(!log.some(l=>/error/.test(l)),log.filter(l=>/error/.test(l)).join());console.log("ten players ok"); }
// found by the audit of 2026-12-26
{ const hero=(id,h)=>{const s=new P("Button",grid,"");s.AddClass("HeroCard");const im=new P("DOTAHeroImage",s,"HeroImage");im.heroid=h;return s},grid=new P("DOTAHeroGridNew",hp,"HeroGrid");
P.prototype.FindChildrenWithClassTraverse=function(c){return this.kids.flatMap(k=>[...(k.cls.has(c)?[k]:[]),...k.FindChildrenWithClassTraverse(c)])};
const pl=[...Array(10).keys()].map(i=>({player_id:i,player_team_id:i<5?2:3,player_steamid:"7656119800000000"+i,player_selected_hero_id:0}));let here=pl.slice(0,8);
global.Game={GetLocalPlayerInfo:()=>pl[6],GetAllPlayerIDs:()=>here.map(p=>p.player_id),GetPlayerInfo:i=>here.find(p=>p.player_id===i)};global.Players={GetLocalPlayer:()=>6};
const empty=()=>{team2("RadiantTeamPlayers",[-1,-1,-1,-1,-1],{});team2("DireTeamPlayers",[0,-1,-1,-1,-1],{0:["IsLocalPlayerPawn"]})};
// the enemies appear one by one: the list of who they are is not frozen at three
here=[...pl.slice(0,3),...pl.slice(5)];empty();DR.foes=null;DR.foeTry=0;DR.lastKey="";drTick(true);assert.equal(DR.foes,null,"three enemies of five");here=pl;drTick(true);assert.equal(DR.foes.ids.length,5);
// a grid of my own holds a hero several times: every copy is marked, and the marks go when the grid is another one
const top=DR.lastTop||[...ctx.FindChildTraverse("D2PTDraftRows").kids].map(r=>r.kids[0].kids[0].heroid),a=[hero(0,top[0]),hero(0,99999),hero(0,top[0])];DR.cards=null;DR.lastKey="";drTick(true);
assert(a[0].cls.has("D2PTRec1")&&a[2].cls.has("D2PTRec1")&&!a[1].cls.has("D2PTRec1"),"every copy");grid.kids=[];const b=hero(0,top[0]);DR.cards=null;DR.lastKey="";drTick(true);assert(b.cls.has("D2PTRec1")&&!a[0].cls.has("D2PTRec1"),"another grid");
// I picked first and nobody else has: my hero is not my own teammate
log.length=0;pl[6].player_selected_hero_id=84;DR.lastKey="";drTick(true);assert(/ allies= /.test(log.filter(l=>l.includes("allies=")).pop()),log.pop());pl[6].player_selected_hero_id=0;
// Captains Mode: the picks stand in a table of their own
ctx.AddClass("CaptainsModeHeroPicking");const cm=new P("Panel",hp,"CaptainsModePicksBans");[["RadiantPick1",84],["DirePick1",50],["RadiantPick2",0]].forEach(([id,h])=>{const im=new P("DOTAHeroImage",new P("Panel",cm,id),"HeroImage");im.heroid=h});
DR.lastKey="";drTick(true);const cl=log.filter(l=>l.includes("allies=")).pop();assert(/enemies=84 allies=50 /.test(cl),cl);ctx.cls.delete("CaptainsModeHeroPicking");
// another draft begins before my heroes have come: the late answer breaks nothing
{const cp=$.CreatePanel;let late=[];const im=P.prototype.SetImage;P.prototype.SetImage=function(u){if(u.includes("pool.png")){late.push(()=>im.call(this,u))}else im.call(this,u)};const sc=$.Schedule;const q=[];$.Schedule=(t,f)=>{t<1?q.push(f):0};
DR.pool={};DR.lastKey="";drTick(true);DR.pool={};for(let i=0;i<40&&(q.length||late.length);i++){late.splice(0).forEach(f=>f());q.splice(0).filter(f=>f.name!=="drTick").forEach(f=>f())}P.prototype.SetImage=im;$.Schedule=sc;assert.deepEqual(DR.pool,{});}
// the strategy screen: the ten cards still ask for news. A match: nothing is searched for at all
hp.actuallayoutwidth=0;drTick();urls.length=0;for(let i=0;i<6;i++)drTick();assert.equal(urls.filter(u=>/live\.png\?r=/.test(u)).length,3,"news in the strategy screen");
ctx.AddClass("Hidden");drTick();let n=0;const f=P.prototype.FindChildTraverse;P.prototype.FindChildTraverse=function(i){n++;return f.call(this,i)};for(let i=0;i<10;i++)drTick();P.prototype.FindChildTraverse=f;assert.equal(n,0,"searches during a match");
// own colours: the box is filled again after its layout has emptied it, and my heroes' numbers are asked outside of it
{ctx.cls.delete("Hidden");hp.actuallayoutwidth=100;let loaded=[];P.prototype.BLoadLayout=function(u){loaded.push(u);this.RemoveAndDeleteChildren();return true};const im=P.prototype.SetImage;P.prototype.SetImage=function(u){if(u.includes("style.png")){this.contentwidth=84;this.contentheight=60}else im.call(this,u)};
DR.wasVis=false;drTick();drTick(true);assert.deepEqual(loaded,["file://{resources}/layout/gem/pick5.xml"]);assert(box.BHasClass("OPT9")&&!box.BHasClass("OPT4")&&ctx.BHasClass("OPT9"),[...box.cls].join());assert.equal(ctx.FindChildTraverse("D2PTDraftRows").kids.length,5);assert(ctx.FindChildTraverse("D2PTDraftData").par===ctx);
// the box is alive: the buttons work, nothing deleted is used; Valve's cards and slots are painted by hand and cleaned again
let style=5989;const shade={0:[0x123,0x456],1:[0xabc,0xdef],4:[0xff8,0x800]};P.prototype.SetImage=function(u){const num=v=>{this.contentwidth=v%100+1;this.contentheight=Math.floor(v/100)+1},m=/shade\.png\?i=c(\d)&w=(\d)/.exec(u);if(u.includes("style.png"))num(style);else if(m)num(shade[m[1]][m[2]]);else im.call(this,u)};
const inside=p=>p.kids.flatMap(k=>[k,...inside(k)]),dead=new Set(inside(box)),mark=P.prototype.RemoveAndDeleteChildren;const turn=v=>{style=v;DR.wasVis=false;DR.tickN=0;drTick();drTick(true)};
b.kids=[];const con=new P("Panel",b,"");con.AddClass("HeroCardContents");const him=new P("DOTAHeroImage",con,"HeroImage");him.heroid=top[0];team2("RadiantTeamPlayers",[84,62,48,22,17],{});
turn(6989);assert.equal(DR.paint.bg,"#123456");assert.equal(DR.paint.ac,"#ff8800");const live=inside(box);assert(live.length>30&&!live.some(k=>dead.has(k)),"built anew");
assert.equal(live.filter(k=>k.BHasClass("D2PTPosBtn")).length,5);box.FindChildTraverse("D2PTPos3").onactivate();assert(box.FindChildTraverse("D2PTPos3").BHasClass("On"),"position button");DR.pos=0;DR.auto=true;
DR.lastKey="";drTick(true);const rec=[...ctx.FindChildTraverse("D2PTDraftRows").kids].map(r=>r.kids[0].kids[0].heroid);him.heroid=rec[0];DR.cards=null;DR.lastKey="";drTick(true);assert.equal(con.style.border,"2px solid #ff8800");
const chip=()=>ctx.FindChildTraverse("RadiantTeamPlayers").FindChildTraverse("D2PTSlotRole");assert.equal(chip().style.backgroundColor,"#123456e0");assert.equal(chip().kids[0].style.washColor,"#abcdef");
him.heroid=84;DR.cards=null;DR.lastKey="";drTick(true);assert.equal(con.style.border,null,"no longer recommended");him.heroid=rec[0];DR.cards=null;DR.lastKey="";drTick(true);assert.equal(con.style.border,"2px solid #ff8800");
turn(431);assert.equal(DR.paint,null);assert.equal(con.style.border,null,"back to a ready theme");assert(b.BHasClass("D2PTRec1"));assert(!chip().style.backgroundColor);assert(box.BHasClass("OPT4")&&!box.BHasClass("OPT9"));P.prototype.SetImage=im;}
assert(!log.some(l=>/ name=/.test(l)),"no player names in the log");assert(!log.some(l=>/error/.test(l)),log.filter(l=>/error/.test(l)).join());console.log("audit ok"); }
