<script setup lang="ts">
import {nextTick,ref,watch} from "vue";
const paths=defineModel<string>({required:true});
const props=defineProps<{disabled?:boolean;placeholder:string;ariaLabel:string}>();
const panel=ref<HTMLElement>();
let serial=0;
const row=(value:string)=>({id:++serial,value});
const lines=(value:string)=>value.split(/\r\n?|\n/);
const rows=ref(lines(paths.value).map(row));
const joined=()=>rows.value.map(r=>r.value).join("\n");
watch(paths,value=>{
 if(value!==joined())rows.value=lines(value).map(row);
});
function publish(focus?:number){
 paths.value=joined();
 if(focus!==undefined)nextTick(()=>panel.value?.querySelectorAll("textarea")[focus]?.focus());
}
function add(i:number){
 rows.value.splice(i+1,0,row(""));
 publish(i+1);
}
function remove(i:number){
 if(rows.value.length===1)rows.value[0].value="";
 else rows.value.splice(i,1);
 publish(Math.min(i,rows.value.length-1));
}
function paste(e:ClipboardEvent,i:number){
 const values=lines(e.clipboardData?.getData("text/plain")||"");
 if(values.length===1)return;
 e.preventDefault();
 const list=values.map(v=>v.trim()).filter(Boolean);
 if(!list.length)return;
 const el=e.target as HTMLTextAreaElement;
 // A pasted list never gets concatenated with a partially edited directory.
 const replace=!el.value.trim()||(el.selectionStart===0&&el.selectionEnd===el.value.length);
 const start=replace?i:i+1;
 rows.value.splice(start,replace?1:0,...list.map(row));
 publish(start+list.length-1);
}
function update(e:Event,i:number){
 const values=lines((e.target as HTMLTextAreaElement).value);
 rows.value[i].value=values[0];
 if(values.length>1)rows.value.splice(i+1,0,...values.slice(1).map(row));
 publish(values.length>1?i+values.length-1:undefined);
}
</script>
<template>
 <div class="mining-paths" ref="panel" role="group" :aria-label="props.ariaLabel">
  <div v-for="(r,i) in rows" :key="r.id" class="path-row">
   <span class="number">{{i+1}}</span>
   <div class="path-field" :data-path="r.value">
    <textarea :aria-label="props.ariaLabel+' '+(i+1)" :value="r.value" :disabled="disabled"
      :placeholder="placeholder" rows="1" wrap="soft" spellcheck="false" autocapitalize="off"
      @paste="paste($event,i)" @input="update($event,i)"
      @keydown.enter="e=>{if(!e.isComposing){e.preventDefault();add(i)}}"/>
   </div>
   <button type="button" class="remove" :aria-label="'移除路径 '+(i+1)" title="移除该行"
     :disabled="disabled||(rows.length===1&&!r.value)" @click="remove(i)">×</button>
  </div>
  <div class="path-actions">
   <button type="button" :disabled="disabled" @click="add(rows.length-1)">＋ 添加路径</button>
   <small>每条路径单独一行，可一次粘贴多条。长路径自动折行。</small>
  </div>
 </div>
</template>
<style scoped>
.mining-paths{flex:0 0 100%;width:100%;min-width:0;display:grid;grid-template-columns:minmax(0,1fr);gap:8px}
.path-row{display:grid;grid-template-columns:42px minmax(0,1fr) 42px;align-items:start;background:#0d141e;border:1px solid #415878;border-radius:7px}
.path-row:focus-within{border-color:#5295ef;box-shadow:0 0 0 1px #5295ef}
.number{line-height:48px;text-align:center;color:#92b9df;font-variant-numeric:tabular-nums}
.path-field{display:grid;min-width:0;border-left:1px solid #2b394b;grid-template-columns:minmax(0,1fr)}
/* An invisible copy sizes the grid by visual lines, including on window resize. */
.path-field::after,.path-field textarea{
 grid-area:1/1;min-width:0;width:100%;box-sizing:border-box;margin:0;min-height:48px;
 white-space:pre-wrap;overflow-wrap:anywhere;word-break:break-all;tab-size:4;
 font:inherit;font-size:15px;line-height:24px;padding:12px;border:0;
}
.path-field::after{content:attr(data-path) "\200b";visibility:hidden;pointer-events:none}
.path-field textarea{height:100%;max-height:none;outline:none;background:transparent;color:inherit;resize:none;overflow:hidden}
.mining-paths button{cursor:pointer;background:none;border:0;color:#93c6ff;padding:0;font:inherit}
.mining-paths button:disabled{opacity:.4;cursor:default}
.mining-paths .remove{font-size:21px;height:48px}
.remove:hover:not(:disabled){color:#ff9c99}
.path-actions{display:flex;align-items:center;gap:6px 14px;flex-wrap:wrap;font-size:13px}
.path-actions small{color:var(--text-muted,#9bb0c4);font-size:12px}
</style>
