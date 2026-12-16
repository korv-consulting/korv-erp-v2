/** @odoo-module **/
import { Component, onWillStart, onMounted, onWillUnmount, useRef, useState, markup } from '@odoo/owl';
import { registry } from '@web/core/registry';
import { useService } from '@web/core/utils/hooks';
import { loadJS } from '@web/core/assets';

class KorvChart extends Component {
    setup() {
        this.canvas=useRef('canvas'); this.chart=null;
        onMounted(()=>this.draw()); onWillUnmount(()=>this.chart?.destroy());
    }
    draw() {
        if (!this.canvas.el) return;
        const c=this.props.chart, colors=['#287bb5','#12a594','#e5a13c','#7964c5','#d65d78','#6787a3','#96a64c'];
        this.chart=new window.Chart(this.canvas.el,{type:c.kind,data:{labels:c.labels,datasets:c.series.map((s,i)=>({label:s.label,data:s.data,backgroundColor:c.kind==='doughnut'?c.labels.map((_,j)=>colors[j%colors.length]):colors[i%colors.length],borderColor:colors[i%colors.length],borderRadius:5,tension:.3,fill:false}))},options:{responsive:true,maintainAspectRatio:false,interaction:{mode:'nearest',intersect:true},plugins:{legend:{display:c.series.length>1||c.kind==='doughnut',position:'bottom'},tooltip:{callbacks:{label:(ctx)=>`${ctx.dataset.label}: ${this.props.format(ctx.raw,c.money)}`}}},onClick:(_event,elements)=>{if(elements.length)this.props.open(c.key,c.filters[elements[0].index]);},scales:c.kind==='doughnut'?{}:{y:{beginAtZero:true,ticks:{callback:(v)=>Intl.NumberFormat('fr-FR',{notation:'compact'}).format(v)}}}}});
    }
}
KorvChart.template='korv_pilotage.Chart';
KorvChart.props=['chart','open','format'];
class Cockpit extends Component {
    setup(){
        this.orm=useService('orm'); this.action=useService('action'); this.notification=useService('notification');
        this.state=useState({company:0,companies:[],start:'',end:'',user:'',admin:false,cards:[],charts:[],quick:[],currency:'',loading:true,revision:0,tab:'all'});
        this.format=this.format.bind(this); this.open=this.open.bind(this); this.quick=this.quick.bind(this);
        onWillStart(async()=>{await loadJS('/web/static/lib/Chart/Chart.js'); const o=await this.orm.call('korv.dashboard','interactive_options',[]); Object.assign(this.state,{company:o.company,companies:o.companies,start:o.today.slice(0,7)+'-01',end:o.today,user:o.user,admin:o.admin}); await this.refresh();});
    }
    format(v,money){return new Intl.NumberFormat('fr-FR',{maximumFractionDigits:0}).format(v)+(money?' '+(this.state.currency==='XAF'?'FCFA':this.state.currency):'');}
    async refresh(){if(!this.state.start||!this.state.end||this.state.start>this.state.end){this.notification.add('Période invalide',{type:'warning'});return;} this.state.loading=true;try{const scope=[Number(this.state.company),this.state.start,this.state.end];const data=await this.orm.call('korv.dashboard','interactive_data',scope);Object.assign(this.state,data);this.loaded=scope;this.state.revision++;if(!this.tabs.some(t=>t[0]===this.state.tab))this.state.tab='all';}catch(e){this.state.cards=[];this.state.charts=[];this.state.quick=[];this.loaded=null;this.notification.add(e.message||'Chargement impossible',{type:'danger'});}finally{this.state.loading=false;}}
    async open(key,extra=[]){if(!this.loaded)return;try{const action = await this.orm.call('korv.dashboard','interactive_open',[...this.loaded,key,extra]); if (typeof action.help === 'string') action.help = markup(action.help); await this.action.doAction(action);}catch(e){this.notification.add(e.message||'Accès impossible',{type:'danger'});}}
    users(){return this.action.doAction('base.action_res_users');}
    get tabs(){const all=[['all','Vue globale'],['sales','Commercial'],['finance','Finance'],['ops','Opérations']];return all.filter(t=>t[0]==='all'||[...this.state.cards,...this.state.quick].some(c=>c.section===t[0]));}
    get filteredCharts(){return this.state.charts.filter(c=>this.state.tab==='all'||c.section===this.state.tab);}
    get filteredCards(){return this.state.cards.filter(c=>this.state.tab==='all'||c.section===this.state.tab);}
    get filteredQuick(){return this.state.quick.filter(c=>this.state.tab==='all'||c.section===this.state.tab);}
    async quick(xmlid){if(!this.loaded)return;try{const action = await this.orm.call('korv.dashboard','interactive_quick',[...this.loaded,xmlid]); if (typeof action.help === 'string') action.help = markup(action.help); await this.action.doAction(action);}catch(e){this.notification.add(e.message||'Accès impossible',{type:'danger'});}}
    exportKpis(){if(!this.loaded)return;const esc=v=>{let s=String(v??'');if(/^[=+@\-]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"';};const rows=[['Société','Du','Au','Indicateur','Valeur','Unité'],...this.filteredCards.map(k=>[this.state.companies.find(c=>c.id===this.loaded[0])?.name,this.loaded[1],this.loaded[2],k.label,k.value,k.money?this.state.currency:'Nombre'])];const blob=new Blob(['\uFEFF'+rows.map(row=>row.map(esc).join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'});const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download='KORV-KPI-'+this.loaded[2]+'.csv';a.click();URL.revokeObjectURL(url);}

}
Cockpit.template='korv_pilotage.Cockpit'; Cockpit.components={KorvChart};
registry.category('actions').add('korv_interactive_cockpit',Cockpit);
