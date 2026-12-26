const fs=require('fs');const http=require('http');
const src=fs.readFileSync(process.argv[2],'utf8');
const K=+process.env.SCALE||1;      // a window lower than 1080: the game gives picture sizes in its own units
let sched=[];let created={};
function mk(type,parent,id){const p={paneltype:type,id:id||'',children:[],classes:new Set(),style:{},parentP:parent,text:'',visible:true,
 contentwidth:0,desiredlayoutwidth:0,actuallayoutwidth:0,contentheight:0,desiredlayoutheight:0,actuallayoutheight:0,actualuiscale_x:K,
 AddClass(c){this.classes.add(c)},RemoveClass(c){this.classes.delete(c)},BHasClass(c){return this.classes.has(c)},SetHasClass(c,v){v?this.classes.add(c):this.classes.delete(c)},
 GetParent(){return this.parentP},GetChildCount(){return this.children.length},GetChild(i){return this.children[i]},
 FindChildTraverse(id){for(const c of this.children){if(c.id===id)return c;const r=c.FindChildTraverse(id);if(r)return r}return null},
 FindChildrenWithClassTraverse(){return []},FindChild(id){return this.children.find(c=>c.id===id)||null},IsSizeValid(){return true},GetPositionWithinWindow(){return this.pos||{x:0,y:0}},RemoveAndDeleteChildren(){this.children=[]},DeleteAsync(){},IsValid(){return true},
 SetPanelEvent(){},SetDialogVariable(){},BCreateChildren(){throw new Error('no')},
 SetImage(u){const self=this;if(u.includes('/log.png')){console.log('LOG',decodeURIComponent(u.split('m=')[1].split('&t=')[0]));return}const m=u.match(/k=v2.*?&i=(\d+)/);if(!m)return;http.get(u,res=>{let b=[];res.on('data',c=>b.push(c));res.on('end',()=>{const B=Buffer.concat(b);self.contentwidth=B.readUInt32BE(16)*K;self.contentheight=B.readUInt32BE(20)*K;self.desiredlayoutwidth=self.actuallayoutwidth=Math.ceil(self.contentwidth);self.desiredlayoutheight=self.actuallayoutheight=Math.ceil(self.contentheight)})})}};
 Object.defineProperty(p,'id',{value:id||'',writable:false});
 if(type==='DOTAShopItem'){p.pos={x:(NI%10)*50,y:200+Math.floor(NI/10)*50};p.actuallayoutwidth=40;p.actuallayoutheight=40;NI++;}if(parent)parent.children.push(p);created[type]=(created[type]||0)+1;return p}
const hud=mk('DOTAHud',null,'Hud');const shop=mk('DOTAHUDShop',hud,'shop');const wrap=mk('Panel',shop,'D2PTWrap');mk('Panel',wrap,'D2PTTabs');mk('Panel',wrap,'D2PTPanel');
let T=0;let NI=0;let CUR=[5,5],RMB=false;const ORD=[];
global.$={GetContextPanel:()=>shop,CreatePanel:(t,p,id)=>mk(t,p,id),Schedule:(d,f)=>f.name==='d2ptKey'?0:sched.push([T+d,f]),Msg:console.log,Localize:s=>s.replace('#',''),DispatchEvent(){}};
global.GameUI={GetCursorPosition:()=>CUR,IsMouseDown:b=>b===1&&RMB,IsShiftDown:()=>false};global.STATE=4;global.CMD={};global.BIND={};global.Game={GetState:()=>STATE,AddCommand(n,f){CMD[n]=f;},CreateCustomKeyBind(k,n){BIND[k]=n;},Time:()=>T,GetDOTATime:()=>900,GetPlayerIDsOnTeam:t=>t==2?[0,1,2,3,4]:[5,6,7,8,9],EmitSound(){},PrepareUnitOrders(o){ORD.push(o.ShopItemName)}};
global.Players={GetLocalPlayer:()=>0,GetPlayerSelectedHero:()=>'npc_dota_hero_antimage',GetPlayerHeroEntityIndex:()=>5,GetGold:()=>99999,GetLocalPlayerPortraitUnit:()=>5,GetTeam:p=>p<5?2:3,GetPlayerSelectedHero:p=>p==0?"npc_dota_hero_antimage":["npc_dota_hero_riki","npc_dota_hero_lion","npc_dota_hero_phantom_assassin","npc_dota_hero_naga_siren","npc_dota_hero_zuus"][p-5]||""};
global.Entities={GetPlayerOwnerID:()=>-1,GetAbilityPoints:()=>0,GetItemInSlot:()=>-1,GetAbilityByName:()=>-1,GetAbility:()=>-1,GetLevel:()=>-1,GetUnitName:()=>'',IsValidEntity:()=>false,IsRealHero:()=>false,_x:{IsValidEntity:()=>true,GetUnitName:()=>"npc_dota_hero_antimage",GetPlayerOwnerID:()=>0,GetItemInSlot:()=>-1,GetAbilityPoints:()=>1,GetAbilityByName:()=>3,GetAbility:()=>3,IsRealHero:()=>true,GetLevel:()=>3,}};
global.Abilities={GetAbilityName:()=>'',GetLevel:()=>0,CanAbilityBeUpgraded:()=>0,GetAbilityType:()=>0,GetMaxLevel:()=>4,GetHeroLevelRequiredToUpgrade:()=>1,IsAttributeBonus:()=>false};

const cb=mk('Panel',hud,'center_block');const inv=mk('DOTAInventory',cb,'inventory');const sl=mk('DOTAAbilityPanel',inv,'inventory_slot_0');const ii=mk('DOTAItemImage',sl,'ItemImage');ii.itemname='item_branches';
const ab=mk('Panel',cb,'AbilitiesAndStatBranch');const abl=mk('Panel',ab,'abilities');const a0=mk('DOTAAbilityPanel',abl,'Ability0');const ai=mk('DOTAAbilityImage',a0,'AbilityImage');ai.abilityname='antimage_mana_break';
const lc=mk('Panel',a0,'AbilityLevelContainer');for(let k=0;k<4;k++)mk('Panel',lc,'LevelUp'+k);const bw=mk('Panel',a0,'ButtonWell');mk('Panel',bw,'ButtonSize');
const lf=mk('DOTAHUDLevelStatsFrame',cb,'level_stats_frame');lf.AddClass('SkillUpgradable');const ll=mk('Label',cb,'LevelLabel');ll.text='1';
const ag=mk('Panel',cb,'AghsStatusContainer');ag.AddClass('HasShard');
sched.push([30,()=>{for(const [sup,want] of [[true,'item_dust,item_ward_sentry'],[false,'item_dust']]){const got=d2ptCounterPicks(['npc_dota_hero_riki'],sup).map(x=>d2ptItemName(x.id)).filter(n=>/dust|sentry/.test(n)).join();if(got!==want){console.log('DETECTION',sup,got);process.exit(1)}}}]);   // invisible enemy
sched.push([29,()=>{const was=D2PT.on,seen=[];for(const d of [true,true,false,true,false]){GameUI.IsKeyDown=c=>c===103&&d;d2ptKey();seen.push(D2PT.on===was);}if(seen.join()!=='false,false,false,true,true'){console.log('F11',seen);process.exit(1)}console.log('F11 ok');}]);
sched.push([30,()=>{const n=D2PT.nodes.map(x=>x.min),q=D2PT.seq.join().replace(/antimage_/g,'');if(!n.length||n.some((m,i)=>i&&m<n[i-1])||!/^(mana_break|blink|counterspell|mana_void)/.test(q)){console.log('PAGE',n,q);process.exit(1)}}]);   // items go by minute, skills by level
sched.push([30,()=>{const bs=a0.FindChildTraverse('ButtonSize');const g=bs.FindChild('D2PTGlow');console.log('HUDTEST glow',!!g&&g.visible,'native',a0.BHasClass('recommended_upgrade'),'owned',JSON.stringify(d2ptOwned()),'src',D2PT.ownedSrc,D2PT.abSrc)}]);
sched.push([31,()=>{const host=mk('Panel',hud,'GlowHost'),was=OPS.last;OPS.last=0;d2ptGlow(host,true,'',['4px','2px']);const g=host.FindChild('D2PTGlow'),one=g.style.border;OPS.last=400;d2ptGlow(host,true,'',['4px','2px']);if(g.style.border===one||g.style.margin!=='4px')throw new Error('the glow does not follow the theme');OPS.last=was;console.log('HUDTEST glow follows the theme',one,'->',g.style.border)}]);
const logs=[];const origGet=http.get;
sched.push([40,()=>{shop.AddClass('ShopOpen');const it=D2PT.itemPanels.filter(x=>x.p.paneltype==='DOTAShopItem');const tgt=it[8];console.log('TARGET',d2ptItemName(tgt.id),'n',it.length,'all',D2PT.itemPanels.length);CUR=[tgt.p.pos.x+5,tgt.p.pos.y+5];sched.push([42,()=>{RMB=true}]);sched.push([42.2,()=>{RMB=false}])}]);sched.push([45,()=>{console.log('ORDERS',ORD.join(','));if(!ORD.length)process.exit(1)}]);
eval(src.replace(/^"use strict";/,''));
(async()=>{for(let k=0;k<40000&&sched.length;k++){sched.sort((a,b)=>a[0]-b[0]);const [t,f]=sched.shift();T=t;f();await new Promise(r=>setTimeout(r,3));if(T>120)break;}
const pnl=shop.FindChildTraverse('D2PTPanel');function dump(p,d){if(d>3)return '';return ' '.repeat(d)+p.paneltype+'.'+[...p.classes].join('.')+(p.text?' "'+p.text+'"':'')+'\n'+p.children.slice(0,6).map(c=>dump(c,d+1)).join('')}
console.log(dump(pnl,0).slice(0,2500));console.log(created);process.exit(0)})();
