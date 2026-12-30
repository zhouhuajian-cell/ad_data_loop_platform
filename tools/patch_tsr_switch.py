"""Add TSR mode to the verified project-aware FrameScreen bundle."""
from pathlib import Path
import sys

def build(src,out):
    s=src.read_text(encoding='utf8')
    def edit(a,b):
        nonlocal s
        if s.count(a)!=1:raise ValueError(a)
        s=s.replace(a,b)
    edit("function Xl(){H.value",'''const tsrSwitch=f(false);let previousPrompt;
    function toggleTsr(){
        if(d.value||P.value)return;
        Ge();
        if(!tsrSwitch.value){
            previousPrompt=[H.value,te.value,re.value,je.value,A.value.slice()];
            H.value=true;te.value="交通标识";re.value="";je.value="";A.value=[];
        }else if(previousPrompt){
            [H.value,te.value,re.value,je.value,A.value]=previousPrompt
        }
        tsrSwitch.value=!tsrSwitch.value;
    }
    function Xl(){H.value''')
    edit('!P.value&&!ot.value?(s(),u("button",{key:4,class:"picker-link",onClick:Xl}', '!tsrSwitch.value&&!P.value&&!ot.value?(s(),u("button",{key:4,class:"picker-link",onClick:Xl}')
    edit('if(!P.value&&H.value&&!te.value.trim())', 'if(!P.value&&tsrSwitch.value){H.value=true;te.value="交通标识";A.value=[]}if(!P.value&&H.value&&!te.value.trim())')
    edit('u("div",Yn,[O(n("input",{class:"target-field"', '''u("div",Yn,[
        n("button",{class:"tsr-toggle",type:"button",role:"switch","aria-checked":tsrSwitch.value,disabled:d.value,onClick:toggleTsr},"TSR 挖掘",8,["aria-checked","disabled"]),
        tsrSwitch.value?(s(),u("div",{class:"tsr-active"},[k("34 类 + Other "),n("small",null,o(tsrFloor(oe.value?Cl.value:qa.value,Ql.value,!!Ue.value.length)),1)])):r("",!0),
        O(n("input",{class:"target-field"''')
    edit('n("span",Cu,[k(a.value.cache_unavailable?', 'n("span",Cu,[k(tsrStatus(a.value)?"TSR 34 类 + Other · "+tsrStatus(a.value)+"　":"",1),k(a.value.cache_unavailable?')
    edit('Object.assign(M,{reuse_tags:', 'Object.assign(M,{tsr_switch:!P.value&&tsrSwitch.value,reuse_tags:')
    helpers=(Path(__file__).resolve().parents[1]/"frontend/src/tsrMining.js").read_text(encoding="utf8")
    out.write_bytes((helpers.replace("export function ","function ")+"\n"+s).encode())
if __name__=="__main__":build(*map(Path,sys.argv[1:]))
