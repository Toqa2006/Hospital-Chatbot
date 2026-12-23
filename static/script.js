const win=document.getElementById("chatWindow");
const launcher=document.getElementById("launcher");
const messages=document.getElementById("messages");
const input=document.getElementById("messageInput");
const form=document.getElementById("chatForm");
const sessionId=(window.crypto&&crypto.randomUUID)?crypto.randomUUID():String(Date.now());

function addMessage(text,who){
  const div=document.createElement("div");
  div.className="message "+who;
  div.textContent=text;
  messages.appendChild(div);
  messages.scrollTop=messages.scrollHeight;
}
async function sendMessage(text){
  if(!text.trim())return;
  addMessage(text,"user");
  input.value="";
  try{
    const response=await fetch("/api/chat",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({session_id:sessionId,message:text})});
    const data=await response.json();
    addMessage(data.reply,"bot");
  }catch(e){addMessage("حدث خطأ في الاتصال. تأكد أن Flask يعمل ثم حاول مرة أخرى.","bot");}
}
launcher.addEventListener("click",()=>win.classList.toggle("open"));
document.getElementById("closeBtn").addEventListener("click",()=>win.classList.remove("open"));
document.getElementById("resetBtn").addEventListener("click",()=>{
  messages.innerHTML="";
  addMessage("بدأنا محادثة جديدة 🌿 اختر حجز موعد أو مواعيدي.","bot");
  // A fresh ID starts a new server-side conversation.
  window.location.reload();
});
form.addEventListener("submit",e=>{e.preventDefault();sendMessage(input.value);});
document.querySelectorAll(".quick-actions button").forEach(btn=>btn.addEventListener("click",()=>sendMessage(btn.dataset.message)));
