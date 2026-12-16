const PROJECTS=[
["Exterior Wave Mural","Wall Murals","Architectural facade artwork in fluid wave forms.","wm-3.webp"],
["Tropical Hummingbird Mural","Wall Murals","Botanical feature mural with hummingbird and tropical foliage.","upload-19.webp"],
["Peacock Botanical Mural","Wall Murals","Royal Indian fauna with feather gradients and gold details.","c-2-opt.webp"],
["Fine Art Stretched Canvas","Custom Paintings","Oversized crane and sun fine-art composition.","upload-8.webp"],
["Expressive Statement Canvas","Custom Paintings","Expressive impasto artwork with cypress silhouettes and golden sun.","upload-11.webp"],
["3D Running Horses Bas-Relief","Sculptures","Dimensional GRC sculpture with dramatic light and shadow.","grc-1-opt.webp"],
["Sculpted Cranes Wall Relief","Sculptures","Dimensional sanctuary art with sculpted cranes.","ws-1.webp"],
["Terracotta & Monstera 3D Relief","Sculptures","Botanical bas-relief with textured terracotta and raised foliage.","upload-18.webp"],
["Sacred Tree & Lotus Triptych","Interior Design","Luxury living room wall art with a bespoke three-panel mural.","upload-12.webp"],
["Artisan Wall & Canvas Styling","Interior Design","Feature mural paired with curated botanical canvases.","upload-14.webp"],
["Gold Botanical Studio Lounge","Interior Design","Metallic gold botanical mural with warm architectural lighting.","hd-10.webp"],
["Artistic Container Pavilion","Commercial","Shipping-container transformation with exterior artistic branding.","c-1.webp"],
["Artisan Cafe Statement Mural","Commercial","Hospitality and cafe wall art with custom illustration.","upload-3.webp"],
["Architectural Facade Installation","Commercial","Large-scale facade installation with architectural detailing.","fc-4.webp"],
["Harmony & Sustainability Mural","Wall Murals","Panoramic Tree of Life mural for an educational environment.","upload-1.webp"],
["This Moment Is Yours Mural","Wall Murals","Warm terracotta figurative mural in sage and cream.","upload-2.webp"],
["Botanical Serenity Portrait","Custom Paintings","Contemporary figurative canvas with teal, ochre and gold accents.","upload-4.webp"],
["Emerald Waters & Koi Canvas","Custom Paintings","Surreal fine art with flowing emerald currents and golden koi.","upload-15.webp"],
["High-Energy Fitness Studio Mural","Commercial","Dynamic wall mural for an athletic training space.","upload-10.webp"],
["Skyline & Heritage Wall Mural","Commercial","Modern city forms and classical architectural references.","upload-21.webp"]
];
document.addEventListener('DOMContentLoaded',()=>{
 const menu=document.querySelector('.menu-btn'),nav=document.querySelector('.nav-links');
 if(nav && !nav.querySelector('[data-account-link]')){const accountLink=document.createElement('a');accountLink.href='account.html';accountLink.textContent='ACCOUNT';accountLink.dataset.accountLink='true';nav.appendChild(accountLink);}
 if(menu&&nav)menu.addEventListener('click',()=>nav.classList.toggle('open'));
 document.querySelectorAll('.nav-links a').forEach(a=>a.addEventListener('click',()=>nav?.classList.remove('open')));
 const items=document.querySelectorAll('.reveal');
 if('IntersectionObserver' in window){const io=new IntersectionObserver(entries=>entries.forEach(e=>{if(e.isIntersecting){e.target.classList.add('visible');io.unobserve(e.target)}}),{threshold:.12});items.forEach(el=>io.observe(el));}else items.forEach(el=>el.classList.add('visible'));
 const grid=document.querySelector('#projectGrid');
 if(grid){grid.innerHTML=PROJECTS.map(([title,category,description,image])=>'<article class="project-card reveal" data-category="'+category+'"><img loading="lazy" src="images/'+image+'" alt="'+title+'"><div class="project-info"><small>'+category+'</small><h3>'+title+'</h3><p>'+description+'</p></div></article>').join('');grid.querySelectorAll('.reveal').forEach(el=>el.classList.add('visible'));}
 document.querySelectorAll('[data-filter]').forEach(btn=>btn.addEventListener('click',()=>{
  const filter=btn.dataset.filter;document.querySelectorAll('[data-filter]').forEach(b=>b.classList.toggle('active',b===btn));
  document.querySelectorAll('[data-category]').forEach(card=>card.hidden=filter!=='all'&&card.dataset.category!==filter);
 }));
 const wall=document.querySelector('.preview-wall');
 document.querySelectorAll('.swatch').forEach(btn=>btn.addEventListener('click',()=>{if(wall)wall.style.background=btn.dataset.color;document.querySelectorAll('.swatch').forEach(b=>b.setAttribute('aria-pressed','false'));btn.setAttribute('aria-pressed','true')}));
 const form = document.querySelector('#enquiryForm');
 if (form) {
  form.addEventListener('submit', async (e) => {
   e.preventDefault();

   const d = new FormData(form);
   const enquiry = {
    name: d.get('name'),
    email: d.get('email'),
    service: d.get('service'),
    message: d.get('message')
   };

   const status = document.querySelector('#formStatus');
   if (status) status.textContent = 'Submitting your enquiry...';

   try {
    const response = await fetch('/api/enquiries', {
     method: 'POST',
     headers: { 'Content-Type': 'application/json' },
     body: JSON.stringify(enquiry)
    });

    const result = await response.json();
    if (!response.ok) {
     throw new Error(result.detail?.[0]?.msg || 'Please check your enquiry details.');
    }

    if (status) status.textContent = result.message;
    form.reset();
   } catch (error) {
    if (status) status.textContent = 'Unable to submit enquiry. Please try again.';
    console.error('Enquiry submission failed:', error);
   }
  });
 }
 document.querySelectorAll('[data-year]').forEach(el=>el.textContent=new Date().getFullYear());
});