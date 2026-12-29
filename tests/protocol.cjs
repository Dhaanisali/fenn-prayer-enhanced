const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const {spawn} = require("node:child_process");
const readline = require("node:readline");
const oldRoot = process.env.PRAYER_PYTHON_BASELINE;
const runtimes = process.env.PRAYER_PYTHON
    || path.join(process.env.USERPROFILE, "AppData", "Local", "Fenn", "runtimes", "python", "python.exe");
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
const walk = (x, f) => x && typeof x === "object" && (f(x) || Object.values(x).some(v => walk(v, f)));
function prepare() {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), "prayer-companion-test-"));
    const city = {name:"Kozhikode",country:"India",region:"Kerala",lat:11.25,lon:75.78,tz:"Asia/Kolkata",
        offset:19800,offset_day:new Date(Date.now()+19800e3).toISOString().slice(0,10)};
    fs.writeFileSync(path.join(dir,"settings.json"), JSON.stringify({auto:false,place:city,places:[city],clock24:true,alerts:false}));
    const hijri = {};
    for(let n=-2;n<=2;n++) hijri[new Date(Date.now()+19800e3+n*86400e3).toISOString().slice(0,10)]=[1448,6,25];
    fs.writeFileSync(path.join(dir,"cache.json"),JSON.stringify({hijri}));
    return dir;
}
async function main(python) {
    const dir=prepare();
    const child=spawn(python?runtimes:path.resolve("target/release/prayer-companion.exe"),python?["main.py"]:[],{
        cwd:python?oldRoot:process.cwd(),windowsHide:true,stdio:["pipe","pipe","pipe"],
        env:{...process.env,FENN_DATA_DIR:dir,PYTHONDONTWRITEBYTECODE:"1",PYTHONIOENCODING:"utf-8"}
    });
    let error="";
    child.stderr.on("data",data=>error+=data);
    child.on("error",err=>error+=err.message);
    const frames=[];
    readline.createInterface({input:child.stdout}).on("line",l=>frames.push(JSON.parse(l)));
    const send=(type,fields={})=>child.stdin.write(JSON.stringify({type,...fields})+"\n");
    const event=(id,value,kind="click")=>send("event",{id,value,kind});
    const last=type=>frames.findLast(f=>f.type===type);
    async function until(type,predicate){
        for(let i=0;i<150;i++){const frame=last(type);if(walk(frame,predicate)) return frame;await wait(25);}
        throw new Error("Missing "+type+" frame. "+error);
    }
    try{
        send("hello",{protocol:1,taskbar:true,accent:"#7C5CFF"});
        send("page_open");
        const home=await until("page",x=>x.text==="Today's prayers");
        const findTimes=(frame)=> {
            const times=[];
            walk(frame,x=>{if(x.mono&&/^\d\d:\d\d$/.test(x.text))times.push(x.text);return false;});
            return times;
        };
        const times=findTimes(home);
        assert.ok(times.length>=6,"The dashboard must show the calculated schedule");
        await until("tile",x=>x.text?.startsWith("in "));
        await until("badge",x=>x.kind==="ring");
        await until("preview",x=>python?x.type==="spacer"&&x.size===14:x.type==="canvas"&&x.width===256);
        if (!python) await until("popup",x=>x.type==="canvas"&&x.width===332&&x.height===218);
        await until("popup",x=>x.id==="bar:open");
        if (!python) {
            assert.ok(!walk(last("bar"),x=>x.id==="bar:hide"),"Fenn provides its own Hide menu item");
            assert.ok(walk(home,x=>x.type==="column"&&x.children?.[0]?.type==="divider"),"Schedule needs a divider before its first row");
        }
        event("nav:location");
        await until("page",x=>x.id==="loc:search");
        await until("page",x=>x.text==="Saved places");
        event("nav:settings");
        await until("page",x=>x.id==="set:taskbar");
        event("dd:school");
        await until("page",x=>x.id==="pick:school:1");
        event("pick:school:1");
        event("set:method");
        await until("page",x=>x.id==="method:4");
        event("method:4");
        event("set:adjust");
        await until("page",x=>x.id==="adj:Fajr:plus");
        event("adj:Fajr:plus");
        event("adj:hijri:minus");
        event("sub:back");
        event("set:taskbar",false,"change");
        await until("bar",x=>x.type==="bar"&&x.segments.length===0);
        event("set:taskbar",true,"change");
        await until("bar",x=>x.type==="bar"&&x.segments.length===1);
        const settings=JSON.parse(fs.readFileSync(path.join(dir,"settings.json"),"utf8"));
        assert.equal(settings.place.name,"Kozhikode");
        assert.equal(settings.school,1);
        assert.equal(settings.method,4);
        assert.equal(settings.adjust.Fajr,1);
        assert.equal(settings.hijri_adjust,-1);
        assert.equal(settings.taskbar,true);
        return times;
    }finally{
        send("shutdown");child.stdin.end();
        await Promise.race([new Promise(resolve=>child.once("exit",resolve)),wait(500)]);
        if(child.exitCode===null)child.kill();
        fs.rmSync(dir,{recursive:true,force:true});
    }
}
(async()=>{
    const rust=await main(false);
    if(oldRoot){
        const python=await main(true);
        assert.deepEqual(rust,python,"The Rust dashboard disagrees with the v3.3.5 dashboard");
    }
    console.log("Passed settings migration, prayer schedule, location, settings, notch, and taskbar protocol checks.");
})().catch(err=>{console.error(err);process.exitCode=1;});
