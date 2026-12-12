"use client";
import CarlaProgress from "./CarlaProgress";

import { Children, cloneElement, isValidElement, useCallback, useEffect, useMemo, useRef, useState } from "react";
import SimReplay from "./SimReplay";
import CarlaDemo from "./CarlaDemo";
import ReviewSimulator from "./ReviewSimulator";
import SelectBox, { type SelectOption } from "./SelectBox";
import ThemeToggle from "./ThemeToggle";
import SystemStatus from "./SystemStatus";
import InfoTip from "./InfoTip";
import DemoCase from "./DemoCase";
import LoginPage from "./LoginPage";
import Tour, { tourKey } from "./Tour";
import { BrandMark, TypeGlyph } from "./TypeGlyph";
import { EventsWorkspace, ReviewWorkspace } from "./WorkspaceScreens";

const API = process.env.NEXT_PUBLIC_API_URL || "/api/v1";
type Role = "admin" | "engineer" | "reviewer";
type AuthUser = { id: string; username: string; name: string; role: Role };
type Run = {id:string;code:string;name:string;dataset:string;status:string;step:string;progress:number;scene_count:number;event_count:number;error_summary?:string|null;is_mock:boolean;notes?:string|null;detector_baseline?:Baseline;ml_rejected_count?:number|null;town05_validation_mode?:string|null;town05_status?:string|null;town05_candidate_count?:number|null;town05_checked_count?:number|null;town05_filtered_count?:number;town05_filter_reasons?:{code:string;message:string;count:number}[]};
type Baseline = "rule" | "rule_ml";
const baselineLabels:Record<Baseline,string>={rule:"Luật 4.4.0",rule_ml:"Luật nới lỏng + ML"};
type Scenario = {id:string;code:string;event_id:string;event_code?:string;run_id:string;event_type:string;scene_id:string;start_time:number;end_time:number;confidence:number|null;status:string;tags:string[];parameters:{key:string;label:string;unit:string;observed:number;range_min:number|string;range_max:number|string;policy_min?:number;policy_max?:number;allowed_min?:number;allowed_max?:number;selected_value?:number}[];xml_status:string;sim_status:string;sim_dirty:boolean;rmse_longitudinal:number|null;rmse_lateral:number|null;failure_reason?:string|null;parent_scenario_id?:string|null;variant_parameters?:Record<string,number>|null;can_submit:boolean;can_download:boolean;is_mock?:boolean;ego_is_proxy?:boolean|null;ego_track_id?:string|null;clip_start?:number|null};
type Entry = {event:{id:string;code:string;event_type:string;scene_id:string;start_time:number;end_time:number;confidence:number|null};scenario:Scenario|null};
const typeLabels:Record<string,string>={cut_in:"Cut-in",hard_braking:"Phanh gấp",pedestrian_crossing:"Người đi bộ băng ngang",oncoming_intrusion:"Lấn làn ngược chiều",cut_out:"Cut-out"};
const tagLabels:Record<string,string>={ego_tong_hop:"Ego minh họa",ego_tu_log:"Ego từ log",duong_cong:"Đường cong",chen_trai:"Chen từ trái",chen_phai:"Chen từ phải",phanh_gap:"Phanh gấp",phanh_rat_gap:"Phanh rất gấp",phanh_khan_cap:"Phanh khẩn cấp",xung_dot_va_cham:"Va chạm",xung_dot_nghiem_trong:"TTC ≤ 1,5 s",near_edge:"Sát đầu/cuối log","washington-dc":"Washington DC"};
const tagLabel=(tag:string)=>tagLabels[tag]??(/^[a-z]+(-[a-z]+)*$/.test(tag)?tag.split("-").map(w=>w[0].toUpperCase()+w.slice(1)).join(" "):tag);
const roleLabels:Record<Role,string>={admin:"Admin",engineer:"Kỹ sư kịch bản",reviewer:"Người duyệt"};
const sourceOptions: SelectOption[] = [
  { value: "av2_val", label: "Argoverse 2 · Validation", description: "Motion Forecasting · split val" },
  { value: "av2_train", label: "Argoverse 2 · Training", description: "Motion Forecasting · split train" },
  { value: "custom", label: "Dataset nội bộ", description: "Đường dẫn trong root dataset đã cấu hình" },
];
const statusLabels:Record<string,string>={queued:"Đang chờ",running:"Đang chạy",succeeded:"Hoàn tất",failed:"Thất bại",draft:"Bản nháp",submitted:"Chờ duyệt",approved:"Đã duyệt",rejected:"Từ chối",changes_requested:"Yêu cầu sửa",passed:"Chạy hết",unknown:"Chưa chạy",valid:"Hợp lệ",invalid:"Không hợp lệ"};
const navItems = [
  { label: "Nạp log", icon: <><path d="M12 16V4m0 0 4 4m-4-4L8 8"/><path d="M5 13v6h14v-6"/></> },
  { label: "Kịch bản", icon: <><rect x="4" y="4" width="16" height="16" rx="2"/><path d="M8 9h8M8 13h5"/></> },
  { label: "Hàng duyệt", icon: <><path d="m7 12 3 3 7-7"/><path d="M5 4h14v16H5z"/></> },
  { label: "Thư viện", icon: <><path d="M5 4h14v16H5z"/><path d="M8 8h8M8 12h8M8 16h5"/></> },
  { label: "Báo cáo", icon: <><path d="M5 20V11M10 20V4M15 20v-7M20 20V8"/></> },
];

/** R53: mỗi vai trò chỉ thấy tab của mình và mở thẳng màn chính. Chỉ là giao diện; backend vẫn kiểm quyền. */
const roleTabs:Record<Role,string[]>={engineer:["Nạp log","Kịch bản","Hàng duyệt","Thư viện"],reviewer:["Hàng duyệt","Thư viện"],admin:["Nạp log","Kịch bản","Hàng duyệt","Thư viện","Báo cáo"]};
const roleHome:Record<Role,string>={engineer:"Nạp log",reviewer:"Hàng duyệt",admin:"Báo cáo"};
/** R63: tab và kịch bản đang mở nằm trên URL để tải lại hoặc gửi link mở đúng chỗ. */
const tabSlugs:Record<string,string>={"Nạp log":"nap-log","Kịch bản":"kich-ban","Hàng duyệt":"hang-duyet","Thư viện":"thu-vien","Báo cáo":"bao-cao"};

export default function Home(){
  const [authUser,setAuthUser]=useState<AuthUser|null>(null),[authLoading,setAuthLoading]=useState(true);
  const [demo,setDemo]=useState(false),[tourOpen,setTourOpen]=useState(false),[menuOpen,setMenuOpen]=useState(false);
  const [tab,setTab]=useState("Nạp log"),[runs,setRuns]=useState<Run[]>([]),[runId,setRunId]=useState(""),[entries,setEntries]=useState<Entry[]>([]),[items,setItems]=useState<Scenario[]>([]),[selected,setSelected]=useState("");
  const [scenarioView,setScenarioView]=useState<"originals"|"variants">("originals");
  const [selectedVariantId,setSelectedVariantId]=useState(""),[variantQuery,setVariantQuery]=useState(""),[variantTypeFilter,setVariantTypeFilter]=useState("all"),[variantStatusFilter,setVariantStatusFilter]=useState("all");
  const [selectedEventId,setSelectedEventId]=useState(""),[selectedReviewId,setSelectedReviewId]=useState(""),[eventQuery,setEventQuery]=useState(""),[reviewQuery,setReviewQuery]=useState(""),[eventTypeFilter,setEventTypeFilter]=useState("all"),[eventStatusFilter,setEventStatusFilter]=useState("all"),[libraryStatus,setLibraryStatus]=useState("all"),[libraryType,setLibraryType]=useState("all"),[dirtyParameterIds,setDirtyParameterIds]=useState<string[]>([]),[sidebarCollapsed,setSidebarCollapsed]=useState(false);
  const parameterDrafts=useRef<Record<string,Scenario["parameters"]>>({});
  const [reviewComments,setReviewComments]=useState<Record<string,string>>({});
  const [workspaceLoading,setWorkspaceLoading]=useState(true),[workspaceError,setWorkspaceError]=useState("");
  const [preflightEnabled,setPreflightEnabled]=useState(false);
  const [source,setSource]=useState("av2_val"),[path,setPath]=useState(""),[limit,setLimit]=useState(50),[name,setName]=useState("AV2 validation run 01"),[types,setTypes]=useState<string[]>(["cut_in","hard_braking","pedestrian_crossing","oncoming_intrusion","cut_out"]),[query,setQuery]=useState(""),[toast,setToast]=useState<{kind:"success"|"error";message:string}|null>(null),[downloadingIds,setDownloadingIds]=useState<string[]>([]);
  const toastTimer=useRef<ReturnType<typeof setTimeout>|null>(null);
  const [simTick,setSimTick]=useState(0);
  const role=authUser?.role??"engineer";
  const visibleNav=navItems.filter(item=>roleTabs[role].includes(item.label));
  useEffect(()=>{if(!authUser)return;setScenarioView("originals");const params=new URLSearchParams(window.location.search);const wanted=Object.keys(tabSlugs).find(label=>tabSlugs[label]===params.get("tab"));setTab(wanted&&roleTabs[authUser.role].includes(wanted)?wanted:roleHome[authUser.role]);const run=params.get("run"),id=params.get("id");if(run)setRunId(run);if(id){if(wanted==="Hàng duyệt")setSelectedReviewId(id);else setSelectedEventId(id);}},[authUser]);
  useEffect(()=>{if(!authUser)return;try{if(!window.localStorage.getItem(tourKey(authUser.role)))setTourOpen(true);}catch{}},[authUser]);
  useEffect(()=>{const sync=()=>setDemo(new URLSearchParams(window.location.search).get("demo")==="ca-mau");sync();window.addEventListener("popstate",sync);return()=>window.removeEventListener("popstate",sync);},[]);
  const openDemo=useCallback(()=>{window.history.pushState(null,"","/?demo=ca-mau");setDemo(true);window.scrollTo(0,0);},[]);
  const closeDemo=useCallback((toLogin=false)=>{window.history.pushState(null,"","/");setDemo(false);if(toLogin)setTimeout(()=>document.getElementById("dang-nhap")?.scrollIntoView({block:"center"}),60);else window.scrollTo(0,0);},[]);
  const tourTab=useCallback((label:string)=>setTab(current=>{if(current!==label&&(label==="Kịch bản"||label==="Hàng duyệt")){setWorkspaceLoading(true);setWorkspaceError("");}return label;}),[]);
  // R65: ngăn kéo menu trên điện thoại đóng bằng Esc.
  useEffect(()=>{if(!menuOpen)return;const onKey=(e:KeyboardEvent)=>{if(e.key==="Escape")setMenuOpen(false);};window.addEventListener("keydown",onKey);return()=>window.removeEventListener("keydown",onKey);},[menuOpen]);
  function showToast(message:string,kind:"success"|"error"="success") {setToast({kind,message});if(toastTimer.current)clearTimeout(toastTimer.current);if(kind==="success")toastTimer.current=setTimeout(()=>setToast(null),4000);}
  useEffect(()=>{try{setSidebarCollapsed(window.localStorage.getItem("scenariominer-sidebar-collapsed")==="true");}catch{}return()=>{if(toastTimer.current)clearTimeout(toastTimer.current);};},[]);
  useEffect(()=>{
    let active=true;
    fetch(`${API}/auth/me`,{credentials:"same-origin"}).then(async response=>{
      if(!response.ok)throw new Error("No active session");
      return response.json();
    }).then((user:AuthUser)=>{if(active)setAuthUser(user);}).catch(()=>{if(active)setAuthUser(null);}).finally(()=>{if(active)setAuthLoading(false);});
    return()=>{active=false;};
  },[]);
  const request=useCallback(async (url:string,init:RequestInit={})=>{
    const response=await fetch(`${API}${url}`,{...init,credentials:"same-origin",headers:{"Content-Type":"application/json",...(init.headers||{})}});
    const data=await response.json().catch(()=>({}));
    if(response.status===401)setAuthUser(null);
    if(!response.ok)throw new Error(data.detail?.message||data.detail||data.message||`HTTP ${response.status}`);
    return data;
  },[]);
  const refreshSequence=useRef(0);
  // Polling 2 s/lần: dữ liệu không đổi thì giữ nguyên state, tránh vẽ lại cả trăm dòng thư viện mỗi lần (làm trễ thao tác).
  const lastPayload=useRef<Record<string,string>>({});
  const changed=(key:string,value:unknown)=>{const text=JSON.stringify(value);if(lastPayload.current[key]===text)return false;lastPayload.current[key]=text;return true;};
  const refresh=useCallback(async()=>{
    const sequence=++refreshSequence.current;
    try{
      const rs:Run[]=await request("/runs");
      if(sequence!==refreshSequence.current)return;
      if(changed("runs",rs))setRuns(rs);
      if(!runId&&rs[0])setRunId(rs[0].id);
      const ev:Entry[]=runId?await request(`/runs/${runId}/events`):[];
      if(sequence!==refreshSequence.current)return;
      if(changed("events",[runId,ev]))setEntries(ev);
      const list:Scenario[]=tab==="Hàng duyệt"?await request("/reviews?status=submitted"):await request("/library?status=draft&status=submitted&status=approved");
      if(sequence!==refreshSequence.current)return;
      if(changed("items",[tab==="Hàng duyệt",list])||Object.keys(parameterDrafts.current).length)setItems(list.map(s=>({...s,parameters:parameterDrafts.current[s.id]??s.parameters})));
      if(!selected&&list[0])setSelected(list[0].id);
      setWorkspaceError("");
    }catch(e){
      if(sequence===refreshSequence.current)setWorkspaceError(e instanceof Error?e.message:String(e));
    }finally{
      if(sequence===refreshSequence.current)setWorkspaceLoading(false);
    }
  },[request,runId,tab,selected]);
  useEffect(()=>{
    if(!authUser)return;
    let active=true;
    let timer:ReturnType<typeof setTimeout>|undefined;
    lastPayload.current={};   // lần đầu sau khi đổi tab/Run/đăng nhập luôn ghi state
    const poll=async()=>{
      await refresh();
      if(active)timer=setTimeout(()=>void poll(),2000);
    };
    void poll();
    return()=>{
      active=false;
      if(timer)clearTimeout(timer);
      refreshSequence.current++;
    };
  },[refresh,authUser]);
  const originalEntries=useMemo(()=>entries.filter(x=>!x.scenario?.parent_scenario_id),[entries]);
  const variantEntries=useMemo(()=>entries.filter(x=>!!x.scenario?.parent_scenario_id),[entries]);
  const eventEntry=useMemo(()=>originalEntries.find(x=>x.event.id===selectedEventId||x.scenario?.id===selectedEventId)||originalEntries[0]||null,[originalEntries,selectedEventId]);
  const eventScenario=eventEntry?.scenario?items.find(x=>x.id===eventEntry.scenario?.id)||eventEntry.scenario:null;
  const variantEntry=useMemo(()=>variantEntries.find(x=>x.event.id===selectedVariantId||x.scenario?.id===selectedVariantId)||variantEntries[0]||null,[variantEntries,selectedVariantId]);
  const variantScenario=variantEntry?.scenario?items.find(x=>x.id===variantEntry.scenario?.id)||variantEntry.scenario:null;
  const sourceCodes=useMemo(()=>Object.fromEntries(entries.filter(x=>x.scenario).map(x=>[x.scenario!.id,x.scenario!.code])),[entries]);
  const reviewScenario=items.find(x=>x.id===selectedReviewId)||items.find(x=>x.status==="submitted")||null;
  const [libraryLimit,setLibraryLimit]=useState(50);
  useEffect(()=>setLibraryLimit(50),[query,libraryType,libraryStatus]);
  const libraryRows=useMemo(()=>items.filter(s=>(!query||s.code.toLowerCase().includes(query.toLowerCase())||s.event_type.includes(query.toLowerCase()))&&(libraryType==="all"||s.event_type===libraryType)&&(libraryStatus==="all"||s.status===libraryStatus)),[items,query,libraryType,libraryStatus]);
  useEffect(()=>{if(!authUser)return;const params=new URLSearchParams();params.set("tab",tabSlugs[tab]??"");if(tab==="Kịch bản"){if(runId)params.set("run",runId);const id=eventEntry?.scenario?.id??eventEntry?.event.id;if(id&&scenarioView==="originals")params.set("id",id);}if(tab==="Hàng duyệt"&&reviewScenario)params.set("id",reviewScenario.id);const next=`${window.location.pathname}?${params.toString()}`;if(next!==`${window.location.pathname}${window.location.search}`)window.history.replaceState(null,"",next);},[authUser,tab,runId,eventEntry,reviewScenario,scenarioView]);
  const chosen=useMemo(()=>tab==="Hàng duyệt"?reviewScenario:tab==="Kịch bản"?(scenarioView==="variants"?variantScenario:eventScenario):items.find(x=>x.id===selected)||entries.find(x=>x.scenario?.id===selected)?.scenario||null,[tab,scenarioView,reviewScenario,eventScenario,variantScenario,items,selected,entries]);
  const currentRun=runs.find(r=>r.id===runId)||null;
  /** Áp ngay kịch bản API trả về (submit, validate, review) để nút mở lại liền; danh sách tải lại ở nền. */
  function applyScenario(value:unknown){if(!value||typeof value!=="object"||!("id" in value)||!("status" in value)||!("parameters" in value))return;const next=value as Scenario;setItems(current=>{const updated=current.map(item=>item.id===next.id?{...item,...next,parameters:parameterDrafts.current[next.id]??next.parameters}:item);return tab==="Hàng duyệt"?updated.filter(item=>item.status==="submitted"):updated;});setEntries(current=>current.map(entry=>entry.scenario?.id===next.id?{...entry,scenario:{...entry.scenario,...next}}:entry));}
  async function act(fn:()=>Promise<unknown>):Promise<boolean>{try{applyScenario(await fn());showToast("Đã cập nhật");void refresh();return true;}catch(e){showToast(e instanceof Error?e.message:String(e),"error");return false;}}
  async function createRun(){await act(async()=>{const r:Run=await request("/runs",{method:"POST",body:JSON.stringify({name,dataset:source,dataset_path:path||null,max_scenes:Number(limit),event_types:types,preflight_enabled:preflightEnabled})});setRunId(r.id);setTab("Nạp log");});}
  async function saveParams():Promise<boolean>{
    if(!chosen)return false;
    const scenarioId=chosen.id;
    const values=chosen.parameters.map(p=>({key:p.key,range_min:Number(String(p.range_min).trim()),range_max:Number(String(p.range_max).trim())}));
    if(values.some(p=>!Number.isFinite(p.range_min)||!Number.isFinite(p.range_max)||p.range_min>p.range_max)){
      showToast("Kiểm tra lại Min/Max: cần là số hữu hạn và Min không lớn hơn Max.","error");
      return false;
    }
    try{
      const saved:Scenario=await request(`/scenarios/${scenarioId}`,{method:"PATCH",body:JSON.stringify({parameters:values})});
      // Use the canonical values returned by the API before clearing the local
      // draft. This keeps the event detail and its polling refresh in sync.
      setItems(current=>current.map(item=>item.id===scenarioId?{...item,...saved}:item));
      setEntries(current=>current.map(entry=>entry.scenario&&entry.scenario.id===scenarioId?{...entry,scenario:{...entry.scenario,...saved}}:entry));
      delete parameterDrafts.current[scenarioId];
      setDirtyParameterIds(current=>current.filter(id=>id!==scenarioId));
      showToast("Đã lưu khoảng Min/Max");
      await refresh();
      return true;
    }catch(error){
      showToast(error instanceof Error?error.message:String(error),"error");
      return false;
    }
  }
  async function createScenarioVariant(scenarioId:string,values:Record<string,number>):Promise<Scenario>{
    const job:{id:string;status:string}=await request(`/scenarios/${scenarioId}/variants`,{method:"POST",body:JSON.stringify({values})});
    for(let attempt=0;attempt<360;attempt++){
      await new Promise(resolve=>setTimeout(resolve,1000));
      const state:{status:string;error?:string|null;scenario?:Scenario|null}=await request(`/scenario-variants/${job.id}`);
      if(state.status==="failed")throw new Error(state.error||"Không tạo được kịch bản mới.");
      if(state.status==="succeeded"&&state.scenario){
        setSelectedVariantId(state.scenario.id);
        await refresh();
        return state.scenario;
      }
    }
    throw new Error("Yêu cầu vẫn đang xử lý quá lâu. Kiểm tra worker rồi thử tải lại danh sách sự kiện.");
  }
  function changeRange(scenarioId:string,key:string,field:"range_min"|"range_max",value:string){const current=parameterDrafts.current[scenarioId]||items.find(x=>x.id===scenarioId)?.parameters||[];const updated=current.map(p=>p.key===key?{...p,[field]:value}:p);parameterDrafts.current[scenarioId]=updated;setDirtyParameterIds(current=>current.includes(scenarioId)?current:[...current,scenarioId]);setItems(xs=>xs.map(x=>x.id===scenarioId?{...x,parameters:updated}:x));}
  async function downloadZip(id:string,approvedLibrary=false){if(downloadingIds.includes(id))return;setDownloadingIds(current=>[...current,id]);try{const endpoint=approvedLibrary?`${API}/library/${id}/download?file=zip`:`${API}/scenarios/${id}/download`;const response=await fetch(endpoint,{credentials:"same-origin"});if(!response.ok){const d=await response.json().catch(()=>({}));throw new Error(d.detail?.message||d.detail||"Không tải được kịch bản.");}const blob=await response.blob();const m=/filename="([^"]+)"/.exec(response.headers.get("Content-Disposition")||"");const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=m?m[1]:`${id}.zip`;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);showToast("Đã tải gói kịch bản.");}catch(e){showToast(e instanceof Error?e.message:String(e),"error");}finally{setDownloadingIds(current=>current.filter(item=>item!==id));}}
  const zipRow=(s:Scenario)=>s.is_mock?null:<div className="download-row"><button className="secondary" disabled={downloadingIds.includes(s.id)} onClick={()=>void downloadZip(s.id)}>{downloadingIds.includes(s.id)?"Đang tải ZIP…":s.status==="approved"?"Tải bản đã duyệt (.zip)":s.status==="submitted"?"Tải bản chờ duyệt (.zip)":"Tải bản nháp (.zip)"}</button></div>;
  const replay=(s:Scenario,withLog=false)=><SimReplay scenarioId={s.id} reloadKey={`${s.sim_status}|${s.rmse_longitudinal}|${simTick}`} request={request} isMock={!!s.is_mock} withLog={withLog} band={s.clip_start==null||s.parent_scenario_id?undefined:{start:s.start_time-s.clip_start,end:s.end_time-s.clip_start,logOffset:s.clip_start}}/>;
  async function download(id:string,kind="xosc"){try{const response=await fetch(`${API}/library/${id}/download?file=${kind}`,{credentials:"same-origin"});if(!response.ok)throw new Error("Không tải được artifact. Kịch bản cần được duyệt và mô phỏng đạt.");const blob=await response.blob();const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=`${id}.${kind}`;a.click();URL.revokeObjectURL(a.href);showToast("Đã tải artifact.");}catch(e){showToast(String(e),"error");}}
  async function logout(){try{await fetch(`${API}/auth/logout`,{method:"POST",credentials:"same-origin"});}finally{setAuthUser(null);setRuns([]);setEntries([]);setItems([]);setSelected("");setSelectedEventId("");setSelectedReviewId("");setDirtyParameterIds([]);parameterDrafts.current={};}}
  if(authLoading)return <main className="auth-loading" role="status">Đang kiểm tra phiên đăng nhập…</main>;
  if(!authUser)return demo?<DemoCase onBack={()=>closeDemo()} onLogin={()=>closeDemo(true)}/>:<LoginPage onLogin={user=>{window.history.replaceState(null,"","/");setAuthUser(user);}} onDemo={openDemo}/>;
  return <div className={`app ${sidebarCollapsed?"sidebar-collapsed":""} ${menuOpen?"menu-open":""}`}><aside className="sidebar" id="app-nav" aria-label="Điều hướng chính"><button type="button" className="drawer-close" aria-label="Đóng menu" onClick={()=>setMenuOpen(false)}><svg viewBox="0 0 20 20" aria-hidden="true"><path d="m5 5 10 10M15 5 5 15"/></svg></button><div className="brand"><BrandMark /><div><b>ScenarioMiner</b></div></div><button type="button" className="sidebar-toggle" aria-label={sidebarCollapsed?"Mở rộng thanh điều hướng":"Thu gọn thanh điều hướng"} aria-expanded={!sidebarCollapsed} title={sidebarCollapsed?"Mở rộng thanh điều hướng":"Thu gọn thanh điều hướng"} onClick={()=>setSidebarCollapsed(value=>{const next=!value;try{window.localStorage.setItem("scenariominer-sidebar-collapsed",String(next));}catch{}return next;})}><svg viewBox="0 0 20 20" aria-hidden="true"><path d={sidebarCollapsed?"m7 4 6 6-6 6":"m13 4-6 6 6 6"}/></svg><span>{sidebarCollapsed?"Mở menu":"Thu gọn menu"}</span></button><div className="nav-label">Không gian làm việc</div>{visibleNav.map(item=><button key={item.label} data-tour={item.label} title={sidebarCollapsed?item.label:undefined} aria-current={tab===item.label?"page":undefined} className={`nav-item ${tab===item.label?"active":""}`} onClick={()=>{setMenuOpen(false);if(tab!==item.label&&(item.label==="Kịch bản"||item.label==="Hàng duyệt")){setWorkspaceLoading(true);setWorkspaceError("");}setTab(item.label);}}><span className="nav-icon" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false">{item.icon}</svg></span><span className="nav-item-copy">{item.label}</span>{item.label==="Hàng duyệt"&&<em>{items.filter(x=>x.status==="submitted").length||""}</em>}</button>)}<SystemStatus api={API} /><div className="drawer-account"><div className="account-identity"><b>{authUser.name}</b>{authUser.name.trim().toLowerCase()!==roleLabels[role].toLowerCase()&&<small>{roleLabels[role]}</small>}</div><div className="drawer-account-actions"><button type="button" className="secondary" onClick={()=>{setMenuOpen(false);setTourOpen(true);}}>? Hướng dẫn</button><ThemeToggle /><button type="button" className="secondary" onClick={()=>void logout()}>Đăng xuất</button></div></div></aside>{menuOpen&&<button type="button" className="drawer-backdrop" aria-label="Đóng menu" tabIndex={-1} onClick={()=>setMenuOpen(false)}/>}
    <main className={`main ${tab==="Hàng duyệt"?"review-main":""}`}><header className="topbar"><div className="crumb sr-only">ScenarioMiner / {tab}</div><div className="mobile-title" aria-hidden="true"><BrandMark /><b>{tab}</b></div><button type="button" className="secondary menu-button" aria-controls="app-nav" aria-expanded={menuOpen} onClick={()=>setMenuOpen(true)}><svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3 5.5h14M3 10h14M3 14.5h14"/></svg>Menu</button><div className="userbox"><button type="button" className="secondary help-button" aria-label="Mở hướng dẫn nhanh" title="Hướng dẫn nhanh" onClick={()=>setTourOpen(true)}>?</button><ThemeToggle /><div className="account-identity"><b>{authUser.name}</b>{authUser.name.trim().toLowerCase()!==roleLabels[role].toLowerCase()&&<small>{roleLabels[role]}</small>}</div><span className="avatar" aria-hidden="true">{role==="admin"?"A":role==="engineer"?"E":"R"}</span><button type="button" className="secondary logout-button" onClick={()=>void logout()}>Đăng xuất</button></div></header>
    <div className={`content ${tab==="Hàng duyệt"?"review-content":""}`}>{tab!=="Hàng duyệt"&&<div className="page-head compact-page-head"><div className="page-title-line"><h1>{tab==="Nạp log"?"Nạp dữ liệu & chạy pipeline":tab==="Kịch bản"?"Kịch bản":tab==="Thư viện"?"Thư viện kịch bản":"Báo cáo đánh giá"}</h1><InfoTip text={tab==="Nạp log"?"Khởi tạo một lần chạy phân tích từ tập dữ liệu trajectory.":tab==="Kịch bản"?"Gốc: kịch bản lấy từ sự kiện phát hiện trong log của Run đang chọn; đối chiếu quỹ đạo, chỉnh khoảng tham số và sinh biến thể. Biến thể: kịch bản sinh từ kịch bản gốc, gom theo nguồn, kiểm chứng và gửi duyệt như kịch bản gốc.":tab==="Thư viện"?"Tra cứu kịch bản đã duyệt, kiểm tra trạng thái và tải gói mô phỏng.":"Xem số liệu đánh giá và phân bố tình huống theo từng Run."}/></div></div>}
    {tab==="Nạp log"&&<><div className="grid two"><section className="card"><h2>Thiết lập đầu vào</h2><label>Nguồn dữ liệu<SelectBox ariaLabel="Nguồn dữ liệu" value={source} options={sourceOptions} className="selectbox--field" onChange={setSource} /></label><label>Thư mục chứa scenario<input value={path} onChange={e=>setPath(e.target.value)} placeholder="Đường dẫn trong root dataset được cấu hình"/></label><div className="grid two"><label>Số scenario tối đa<input type="number" min="1" value={limit} onChange={e=>setLimit(+e.target.value)}/></label><label>Tên lần chạy<input value={name} onChange={e=>setName(e.target.value)}/></label></div><label>Loại tình huống cần phát hiện</label><div className="checks">{Object.entries(typeLabels).map(([k,v])=><label className="check type-check" key={k}><input type="checkbox" checked={types.includes(k)} onChange={e=>setTypes(e.target.checked?[...types,k]:types.filter(t=>t!==k))}/><TypeGlyph type={k}/>{v}</label>)}</div><label className="preflight-option"><span className="preflight-option__copy"><span className="preflight-option__title">Kiểm chứng Preflight</span><span className="preflight-option__description">Kiểm tra kịch bản trên CARLA Town05 trước khi lưu.</span></span><span className="preflight-option__control"><span className="preflight-option__state" aria-hidden="true">{preflightEnabled?"Bật":"Tắt"}</span><span className="preflight-switch"><input type="checkbox" role="switch" checked={preflightEnabled} onChange={e=>setPreflightEnabled(e.target.checked)}/><span className="preflight-switch__track" aria-hidden="true"/></span></span></label><div className="actions"><button className="primary" disabled={!types.length||(role!=="engineer"&&role!=="admin")} onClick={()=>void createRun()}>Chạy pipeline</button><button className="secondary" onClick={()=>{setPath("");setLimit(50);setPreflightEnabled(false);setTypes(["cut_in","hard_braking","pedestrian_crossing"]);}}>Đặt lại</button></div></section><section className="card"><h2>Tiến độ lần chạy</h2>{runs.find(r=>r.id===runId)?<><RunProgress run={runs.find(r=>r.id===runId)!}/>{!runs.find(r=>r.id===runId)?.is_mock && runs.find(r=>r.id===runId)?.town05_validation_mode!=="disabled" && <CarlaProgress runId={runId} request={request}/>}</>:<p className="muted">Chưa có lần chạy.</p>}</section></div><section className="card table-card"><h2>Các lần chạy gần đây</h2><Table headers={["Mã lần chạy","Tập log","Kịch bản","Sự kiện","Trạng thái"]}>{runs.map(r=><tr key={r.id} className={`run-row ${r.id===runId?"is-selected":""}`} aria-selected={r.id===runId} tabIndex={0} onClick={()=>setRunId(r.id)} onKeyDown={e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();setRunId(r.id);}}}><td><b>{r.code}</b><small>{r.name}</small></td><td>{r.dataset}</td><td className="num">{r.scene_count}</td><td className="num">{r.event_count}</td><td><span className={`badge ${r.status}`}>{statusLabels[r.status]||r.status}</span></td></tr>)}</Table></section></>}
    {tab==="Kịch bản"&&scenarioView==="originals"&&<EventsWorkspace
      viewCounts={{originals:originalEntries.length,variants:variantEntries.length}}
      onViewChange={setScenarioView}
      runs={runs}
      runId={runId}
      onRunChange={id=>{setRunId(id);setEntries([]);setSelectedEventId("");setWorkspaceLoading(true);setWorkspaceError("");}}
      run={currentRun}
      entries={originalEntries}
      selectedId={eventEntry?(eventEntry.scenario?.id??eventEntry.event.id):""}
      selectedEntry={eventEntry}
      query={eventQuery}
      onQuery={setEventQuery}
      eventTypeFilter={eventTypeFilter}
      onEventTypeFilter={setEventTypeFilter}
      eventStatusFilter={eventStatusFilter}
      onEventStatusFilter={setEventStatusFilter}
      onSelect={setSelectedEventId}
      scenario={eventScenario}
      isDirty={!!eventScenario && dirtyParameterIds.includes(eventScenario.id)}
      role={role}
      loading={workspaceLoading}
      error={workspaceError}
      replay={eventScenario?replay(eventScenario,true):null}
      download={eventScenario?zipRow(eventScenario):null}
      onRangeChange={changeRange}
      onSave={saveParams}
      onCreateVariant={values=>eventScenario?createScenarioVariant(eventScenario.id,values):Promise.reject(new Error("Hãy chọn kịch bản trước."))}
      onSuggest={(count,constraints,relax)=>eventScenario?request(`/scenarios/${eventScenario.id}/variants/suggest`,{method:"POST",body:JSON.stringify(constraints?{count,constraints,relax:relax??[]}:{count})}):Promise.reject(new Error("Hãy chọn kịch bản trước."))}
      onCreatePicked={async items=>{if(!eventScenario)throw new Error("Hãy chọn kịch bản trước.");const res=await request(`/scenarios/${eventScenario.id}/variants/batch`,{method:"POST",body:JSON.stringify({items})});await refresh();return res;}}
      onJobStatus={async jobId=>{const state=await request(`/scenario-variants/${jobId}`);if(state.status==="succeeded"||state.status==="failed")void refresh();return state;}}
      onAskAssist={prompt=>eventScenario?request(`/scenarios/${eventScenario.id}/parameter-assist`,{method:"POST",body:JSON.stringify({prompt})}):Promise.reject(new Error("Hãy chọn kịch bản trước."))}
      onAssistHistory={()=>eventScenario?request(`/scenarios/${eventScenario.id}/parameter-assist`):Promise.resolve([])}
      onValidate={async()=>{if(!eventScenario)return false;const succeeded=await act(()=>request("/scenarios/"+eventScenario.id+"/validate",{method:"POST"}));if(succeeded)setSimTick(x=>x+1);return succeeded;}}
      onSubmit={async()=>!!eventScenario&&await act(()=>request("/scenarios/"+eventScenario.id+"/submit",{method:"POST"}))}
      onRetry={()=>void refresh()}
      demo={<CarlaDemo/>}
      typeLabels={typeLabels}
      onOpenVariant={id=>{setSelectedVariantId(id);setScenarioView("variants");}}
    />}
    {tab==="Kịch bản"&&scenarioView==="variants"&&<EventsWorkspace
      mode="variants"
      viewCounts={{originals:originalEntries.length,variants:variantEntries.length}}
      onViewChange={setScenarioView}
      sourceCodes={sourceCodes}
      onOpenSource={id=>{setSelectedEventId(id);setScenarioView("originals");}}
      runs={runs}
      runId={runId}
      onRunChange={id=>{setRunId(id);setEntries([]);setSelectedVariantId("");setWorkspaceLoading(true);setWorkspaceError("");}}
      run={currentRun}
      entries={variantEntries}
      selectedId={variantEntry?(variantEntry.scenario?.id??variantEntry.event.id):""}
      selectedEntry={variantEntry}
      query={variantQuery}
      onQuery={setVariantQuery}
      eventTypeFilter={variantTypeFilter}
      onEventTypeFilter={setVariantTypeFilter}
      eventStatusFilter={variantStatusFilter}
      onEventStatusFilter={setVariantStatusFilter}
      onSelect={setSelectedVariantId}
      scenario={variantScenario}
      isDirty={!!variantScenario && dirtyParameterIds.includes(variantScenario.id)}
      role={role}
      loading={workspaceLoading}
      error={workspaceError}
      replay={variantScenario?replay(variantScenario):null}
      download={variantScenario?zipRow(variantScenario):null}
      onRangeChange={changeRange}
      onSave={saveParams}
      onCreateVariant={values=>variantScenario?createScenarioVariant(variantScenario.id,values):Promise.reject(new Error("Hãy chọn kịch bản trước."))}
      onSuggest={(count,constraints,relax)=>variantScenario?request(`/scenarios/${variantScenario.id}/variants/suggest`,{method:"POST",body:JSON.stringify(constraints?{count,constraints,relax:relax??[]}:{count})}):Promise.reject(new Error("Hãy chọn kịch bản trước."))}
      onCreatePicked={async items=>{if(!variantScenario)throw new Error("Hãy chọn kịch bản trước.");const res=await request(`/scenarios/${variantScenario.id}/variants/batch`,{method:"POST",body:JSON.stringify({items})});await refresh();return res;}}
      onJobStatus={async jobId=>{const state=await request(`/scenario-variants/${jobId}`);if(state.status==="succeeded"||state.status==="failed")void refresh();return state;}}
      onAskAssist={prompt=>variantScenario?request(`/scenarios/${variantScenario.id}/parameter-assist`,{method:"POST",body:JSON.stringify({prompt})}):Promise.reject(new Error("Hãy chọn kịch bản trước."))}
      onAssistHistory={()=>variantScenario?request(`/scenarios/${variantScenario.id}/parameter-assist`):Promise.resolve([])}
      onValidate={async()=>{if(!variantScenario)return false;const succeeded=await act(()=>request("/scenarios/"+variantScenario.id+"/validate",{method:"POST"}));if(succeeded)setSimTick(x=>x+1);return succeeded;}}
      onSubmit={async()=>!!variantScenario&&await act(()=>request("/scenarios/"+variantScenario.id+"/submit",{method:"POST"}))}
      onRetry={()=>void refresh()}
      demo={<CarlaDemo/>}
      typeLabels={typeLabels}
      onOpenVariant={setSelectedVariantId}
    />}
    {tab==="Hàng duyệt"&&<ReviewWorkspace
      scenarios={items.filter(x=>x.status==="submitted")}
      selectedId={reviewScenario?.id??""}
      query={reviewQuery}
      onQuery={setReviewQuery}
      onSelect={setSelectedReviewId}
      scenario={reviewScenario}
      role={role}
      loading={workspaceLoading}
      error={workspaceError}
      onRetry={()=>void refresh()}
      simulator={reviewScenario?<ReviewSimulator key={reviewScenario.id} scenarioId={reviewScenario.id} isMock={!!reviewScenario.is_mock} eventType={reviewScenario.event_type} request={request} api={API}/>:null}
      download={reviewScenario?zipRow(reviewScenario):null}
      comment={reviewScenario?reviewComments[reviewScenario.id]??"":""}
      onComment={value=>{if(reviewScenario)setReviewComments(current=>({...current,[reviewScenario.id]:value}));}}
      onDecision={async decision=>{if(!reviewScenario)return false;const note=reviewComments[reviewScenario.id]??"";const succeeded=await act(()=>request("/scenarios/"+reviewScenario.id+"/review",{method:"POST",body:JSON.stringify({decision,comment:decision==="approve"?null:note})}));if(succeeded)setReviewComments(current=>({...current,[reviewScenario.id]:""}));return succeeded;}}
      typeLabels={typeLabels}
    />}
    {tab==="Thư viện"&&<section className="card table-card library-card"><div className="library-toolbar"><label className="sr-only" htmlFor="library-search">Tìm mã kịch bản hoặc loại tình huống</label><input id="library-search" type="search" placeholder="Tìm mã kịch bản hoặc loại tình huống…" value={query} onChange={e=>setQuery(e.target.value)}/><SelectBox ariaLabel="Lọc thư viện theo loại tình huống" value={libraryType} options={[{value:"all",label:"Tất cả loại"},...Object.entries(typeLabels).map(([value,label])=>({value,label}))]} className="selectbox--filter" onChange={setLibraryType}/><SelectBox ariaLabel="Lọc thư viện theo trạng thái duyệt" value={libraryStatus} options={[{value:"all",label:"Tất cả trạng thái"},{value:"draft",label:"Bản nháp"},{value:"submitted",label:"Chờ duyệt"},{value:"approved",label:"Đã duyệt"}]} className="selectbox--filter" onChange={setLibraryStatus}/><span className="library-result-count">{libraryRows.length}/{items.length} kịch bản</span></div><Table headers={["Mã kịch bản","Loại tình huống","Nhãn","Trạng thái duyệt","Kiểm chứng esmini","Gói"]}>{libraryRows.slice(0,libraryLimit).map(s=><tr key={s.id}><td><b className="code-cell">{s.code}</b></td><td><span className="type-cell"><TypeGlyph type={s.event_type}/>{typeLabels[s.event_type]??s.event_type}</span></td><td>{s.tags.length?<span className="tag-list">{s.tags.map(tag=><span className={`tag-chip${tag.startsWith("xung_dot_")?" is-risk":""}`} key={tag} title={tag}>{tagLabel(tag)}</span>)}</span>:<span className="muted">—</span>}</td><td><span className={`badge ${s.status}`}>{statusLabels[s.status]??s.status}</span></td><td><span className={`badge ${s.sim_status}`}>{statusLabels[s.sim_status]??s.sim_status}</span></td><td><button className="link" disabled={!s.can_download||downloadingIds.includes(s.id)} title={!s.can_download?"Chỉ tải kịch bản từ lần chạy thật đã duyệt và mô phỏng đạt":"Tải .xosc và .xodr dạng ZIP"} onClick={()=>void downloadZip(s.id,true)}>{downloadingIds.includes(s.id)?"Đang tải…":s.can_download?"Tải bản đã duyệt":"Chưa duyệt"}</button></td></tr>)}</Table>{libraryRows.length>libraryLimit&&<div className="library-more"><span>Đang hiện {libraryLimit}/{libraryRows.length} kịch bản</span><button type="button" className="secondary" onClick={()=>setLibraryLimit(value=>value+50)}>Hiện thêm 50</button></div>}{!items.length&&<div className="workspace-empty"><b>Thư viện đang trống</b><span>Kịch bản đã được chấp nhận và kiểm chứng sẽ xuất hiện ở đây.</span></div>}{items.length>0&&!items.some(s=>(!query||s.code.toLowerCase().includes(query.toLowerCase())||s.event_type.includes(query.toLowerCase()))&&(libraryType==="all"||s.event_type===libraryType)&&(libraryStatus==="all"||s.status===libraryStatus))&&<div className="workspace-empty"><b>Không có kết quả phù hợp</b><span>Thử đổi loại tình huống, trạng thái hoặc cụm từ tìm kiếm.</span></div>}</section>}
    {tab==="Báo cáo"&&<Report runs={runs} selected={runId} setSelected={setRunId} request={request}/>}
    </div></main>{toast&&<div className={`toast toast-${toast.kind}`} role={toast.kind==="error"?"alert":"status"} aria-live={toast.kind==="error"?"assertive":"polite"}><span>{toast.message}</span><button type="button" aria-label="Đóng thông báo" onClick={()=>setToast(null)}>Đóng</button></div>}{tourOpen&&<Tour role={role} onTab={tourTab} onClose={()=>setTourOpen(false)}/>}</div>
}

function RunProgress({run}:{run:Run}){
  const steps=["read","normalize","detect","parameters","generate_and_sim"],
    labels=["Đọc và chuẩn hóa log","Tiền xử lý quỹ đạo","Phát hiện sự kiện","Trích tham số",run.is_mock?"Sinh .xosc và chạy esmini":"Sinh .xosc, chạy esmini và preflight Town05"],
    idx=steps.indexOf(run.step),progress=Math.max(0,Math.min(100,run.progress??0));
  function state(i:number){if(run.status==="succeeded")return "Xong";if(run.status==="failed")return idx>=0&&i<idx?"Xong":idx===i?"Thất bại":"Chưa chạy";if(run.status==="queued")return "Đang chờ";if(run.status==="running")return idx<0?"Chưa có trạng thái bước":i<idx?"Xong":i===idx?"Đang chạy":"Chờ";return "Chưa có trạng thái";}
  return <><div className="progress-head"><b>{run.code} · {statusLabels[run.status]??run.status}{!run.is_mock&&run.detector_baseline&&<small className="muted"> · {baselineLabels[run.detector_baseline]}</small>}</b><span>{progress}%</span></div><div className="progress" role="progressbar" aria-label="Tiến độ xử lý Run" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress}><i style={{width:`${progress}%`}}/></div><div className="steps">{labels.map((x,i)=><div className={`step ${({"Xong":"is-done","Đang chạy":"is-running","Thất bại":"step-failed"} as Record<string,string>)[state(i)]??"is-waiting"}`} key={x}><span className="step-no" aria-hidden="true">{state(i)==="Xong"?<svg viewBox="0 0 16 16"><path d="m4 8.5 2.5 2.5L12 5.5"/></svg>:i+1}</span><span>{x}</span><small>{state(i)}</small></div>)}</div>
    {run.town05_status&&<div role="status" aria-label="Town05 preflight">
      <p><b>Town05: {run.town05_status==="preflight_passed"?"Preflight đạt":run.town05_status==="preflight_failed"?"Preflight không hoàn tất":run.town05_status==="passed"?"Đã render (Run cũ)":run.town05_status==="failed"?"Không hoàn tất":"Đang preflight"}</b> · {run.town05_checked_count??0}/{run.town05_candidate_count??0} ứng viên · Loại {run.town05_filtered_count??0}</p>
            {run.town05_status==="preflight_passed"&&<p className="muted">{run.event_count>0
        ? `Giữ ${run.event_count} scenario có Town05 preflight đạt.`
        : (run.town05_candidate_count??0)>0
          ? "Không có scenario nào vượt qua Town05 preflight; không tạo Event/Scenario hay video."
          : "Không có ứng viên để preflight Town05; không tạo Event/Scenario hay video."}</p>}
            {!!run.town05_filter_reasons?.length&&<ul className="muted">{run.town05_filter_reasons.map(reason=><li key={reason.code}>{reason.message} ({reason.count})</li>)}</ul>}
    </div>}
    {!run.is_mock&&!run.town05_validation_mode&&!run.town05_status&&run.status==="succeeded"&&<p className="muted">Run cũ, chưa qua bộ lọc Town05.</p>}
    {run.is_mock&&<p className="mock-note">Kết quả adapter mock; chưa gọi pipeline thật hoặc esmini.</p>}{run.error_summary&&<p className="error" role="alert">{run.error_summary}</p>}</>;
}
/** R65: mỗi ô mang nhãn cột (data-label) để trên điện thoại bảng hiện thành thẻ xếp dọc. */
function Table({headers,children}:{headers:string[];children:React.ReactNode}){const rows=Children.map(children,row=>isValidElement<{children?:React.ReactNode}>(row)?cloneElement(row,{},Children.map(row.props.children,(cell,i)=>isValidElement(cell)?cloneElement(cell as React.ReactElement<Record<string,unknown>>,{"data-label":headers[i]}):cell)):row);return <div className="table-wrap"><table className="stack-table"><thead><tr>{headers.map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>{rows}</tbody></table></div>}
function Report({runs,selected,setSelected,request}:{runs:Run[];selected:string;setSelected:(s:string)=>void;request:(u:string,i?:RequestInit)=>Promise<any>}){const [report,setReport]=useState<any>(null),[loading,setLoading]=useState(false),[error,setError]=useState(""),[retry,setRetry]=useState(0);useEffect(()=>{let active=true;if(!selected){setReport(null);setLoading(false);return;}setLoading(true);setError("");request(`/runs/${selected}/report`).then(value=>{if(active)setReport(value);}).catch(reason=>{if(active){setReport(null);setError(reason instanceof Error?reason.message:String(reason));}}).finally(()=>{if(active)setLoading(false);});return()=>{active=false;};},[selected,request,retry]);const s=report?.summary,metrics=report?.metrics,run=runs.find(item=>item.id===selected);const vn=(value:number,digits=2)=>new Intl.NumberFormat("vi-VN",{maximumFractionDigits:digits}).format(value);
  // R63: pass rate API là tỉ lệ 0–1; RMSE là trung vị (m), 2 chữ số.
  const metricCards:[string,string|null,string][]=[["Precision",metrics?.precision==null?null:vn(metrics.precision),"Chưa có nhãn"],["Recall",metrics?.recall==null?null:vn(metrics.recall),"Chưa có nhãn"],["Tỉ lệ chạy hết trên esmini",s?.simulation_pass_rate==null?null:`${vn(s.simulation_pass_rate*100,1)}%`,"Chưa có số đo"],["RMSE dọc / ngang (trung vị)",s?.rmse_longitudinal==null?null:`${vn(s.rmse_longitudinal)} / ${s.rmse_lateral==null?"—":vn(s.rmse_lateral)} m`,"Chưa có số đo"]];const distribution=Object.entries((report?.distribution||{}) as Record<string,number>);const distributionMax=Math.max(1,...distribution.map(([,value])=>Number(value)||0));return <><div className="report-context"><label>Lần chạy<SelectBox ariaLabel="Chọn Run cho báo cáo" value={selected} options={runs.map(r=>({value:r.id,label:r.code,description:r.dataset+" · "+r.name}))} className="selectbox--field" onChange={setSelected} placeholder="Chọn lần chạy"/></label>{run&&<div><b>{run.code}</b><span>{run.dataset} · {run.scene_count} scene · {run.event_count} sự kiện · {statusLabels[run.status]??run.status}</span></div>}</div>{error?<div className="workspace-empty" role="alert"><b>Không tải được báo cáo</b><span>{error}</span><button className="secondary" type="button" onClick={()=>setRetry(value=>value+1)}>Thử lại</button></div>:loading?<div className="workspace-skeleton" role="status" aria-busy="true" aria-label="Đang tải báo cáo"><span/><span/><span/><i/><small>Đang tải số liệu Run…</small></div>:!selected?<div className="workspace-empty"><b>Chọn một lần chạy</b></div>:<><div className="grid four">{metricCards.map(([label,value,missing])=><section className="card metric" key={label}><small>{label}</small>{value==null?<strong className="is-missing">{missing}</strong>:<strong>{value}</strong>}</section>)}</div>{report?.is_mock&&<p className="mock-note">Run này dùng dữ liệu mock.</p>}<section className="card"><h2>Phân bố tình huống</h2>{distribution.length?<div className="distribution-list">{distribution.map(([key,value])=><div className="distribution" key={key}><span className="type-cell"><TypeGlyph type={key}/>{typeLabels[key]??key}</span><i aria-hidden="true"><em style={{width:`${(Number(value)||0)/distributionMax*100}%`}}/></i><b>{String(value)}</b></div>)}</div>:<p className="muted">Run này chưa có dữ liệu phân bố.</p>}<p className="muted">Thời gian xử lý thực tế: {s?.processing_seconds==null?"chưa có dữ liệu":`${vn(s.processing_seconds,1)} giây`}.</p></section></>}</>}
