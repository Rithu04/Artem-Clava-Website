const API_BASE = '/api';
const api = async (path, options={}) => {
 const response = await fetch(API_BASE + path, {credentials:'include', ...options, headers:{'Content-Type':'application/json', ...(options.headers||{})}});
 const data = await response.json().catch(()=>({detail:'Unexpected server response'}));
 if(!response.ok) throw new Error(data.detail || 'Something went wrong');
 return data;
};
const showMessage=(id,message)=>{const el=document.getElementById(id);if(el)el.textContent=message;};
document.addEventListener('DOMContentLoaded',()=>{
 const tabs=document.querySelectorAll('[data-mode]');
 tabs.forEach(tab=>tab.addEventListener('click',()=>{
  tabs.forEach(t=>t.classList.toggle('active',t===tab));
  document.getElementById('loginForm').hidden=tab.dataset.mode!=='login';
  document.getElementById('registerForm').hidden=tab.dataset.mode!=='register';
 }));
 const register=document.getElementById('registerForm');
 if(register)register.addEventListener('submit',async e=>{
  e.preventDefault();const f=new FormData(register);
  try{const result=await api('/auth/register',{method:'POST',body:JSON.stringify({name:f.get('name'),email:f.get('email'),password:f.get('password')})});
   showMessage('registerStatus',result.message+' You can now log in.');register.reset();
   document.querySelector('[data-mode="login"]').click();
   document.querySelector('#loginForm [name=email]').value=f.get('email');
  }catch(err){showMessage('registerStatus',err.message);}
 });
 const login=document.getElementById('loginForm');
 if(login)login.addEventListener('submit',async e=>{
  e.preventDefault();const f=new FormData(login);showMessage('loginStatus','Signing you in…');
  try{const result=await api('/auth/login',{method:'POST',body:JSON.stringify({email:f.get('email'),password:f.get('password')})});
   location.href=result.role==='admin'?'admin.html':'dashboard.html';
  }catch(err){showMessage('loginStatus',err.message);}
 });
 document.querySelectorAll('[data-logout]').forEach(btn=>btn.addEventListener('click',async()=>{try{await api('/auth/logout',{method:'POST'});}finally{location.href='index.html';}}));
 if(document.getElementById('profilePanel'))loadDashboard();
 if(document.getElementById('adminEnquiries'))loadAdmin();
});
async function loadDashboard(){
 try{const {user}=await api('/auth/me');if(user.role==='admin'){location.href='admin.html';return;}
  document.getElementById('welcomeName').textContent=user.name;
  document.getElementById('profilePanel').innerHTML='<div class="profile-mark">'+escapeHtml(user.name.slice(0,1).toUpperCase())+'</div><div><strong>'+escapeHtml(user.name)+'</strong><small>'+escapeHtml(user.email)+' · Customer account</small></div>';
  const result=await api('/auth/my-enquiries');const host=document.getElementById('myEnquiries');
  host.innerHTML=result.enquiries.length?result.enquiries.map(item=>'<article class="enquiry-card"><div class="enquiry-card-top"><div><h3>'+escapeHtml(item.service)+'</h3><small>Enquiry #'+item.id+'</small></div></div><p>'+escapeHtml(item.message)+'</p></article>').join(''):'<div class="empty-state">No enquiries yet. When you contact the studio using this email address, your enquiries will appear here.</div>';
 }catch(e){location.href='account.html';}
}
async function loadAdmin(){
 try{const {user}=await api('/auth/me');if(user.role!=='admin'){location.href='dashboard.html';return;}
  const result=await api('/admin/enquiries');const host=document.getElementById('adminEnquiries');
  document.getElementById('adminStats').innerHTML='<div class="admin-stat"><strong>'+result.total+'</strong><span>Total enquiries</span></div><div class="admin-stat"><strong>'+new Set(result.enquiries.map(x=>x.email)).size+'</strong><span>Client emails</span></div><div class="admin-stat"><strong>Live</strong><span>Demo database</span></div>';
  host.innerHTML=result.enquiries.length?result.enquiries.map(item=>'<article class="enquiry-card" data-id="'+item.id+'"><div class="enquiry-card-top"><div><h3>'+escapeHtml(item.name)+'</h3><small>Enquiry #'+item.id+' · '+escapeHtml(item.email)+'</small></div><small>'+escapeHtml(item.service)+'</small></div><p>'+escapeHtml(item.message)+'</p><div class="admin-actions"><select aria-label="Service category"><option>'+escapeHtml(item.service)+'</option><option>Wall Murals</option><option>Custom Paintings</option><option>Sculptures & 3D Relief</option><option>Art-Infused Interior Design</option><option>Commercial & Experiential Art</option></select><button data-update="'+item.id+'">Update category</button><button data-delete="'+item.id+'">Delete enquiry</button></div></article>').join(''):'<div class="empty-state">No enquiries have been submitted yet.</div>';
  host.querySelectorAll('[data-update]').forEach(btn=>btn.addEventListener('click',async()=>{const card=btn.closest('[data-id]');try{await api('/admin/enquiries/'+btn.dataset.update,{method:'PUT',body:JSON.stringify({service:card.querySelector('select').value})});showMessage('adminStatus','Enquiry category updated.');loadAdmin();}catch(e){showMessage('adminStatus',e.message);}}));
  host.querySelectorAll('[data-delete]').forEach(btn=>btn.addEventListener('click',async()=>{if(!confirm('Delete this demo enquiry?'))return;try{await api('/admin/enquiries/'+btn.dataset.delete,{method:'DELETE'});showMessage('adminStatus','Enquiry deleted.');loadAdmin();}catch(e){showMessage('adminStatus',e.message);}}));
 }catch(e){location.href='account.html';}
}
document.getElementById('refreshAdmin')?.addEventListener('click',loadAdmin);
function escapeHtml(value){return String(value??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));}
