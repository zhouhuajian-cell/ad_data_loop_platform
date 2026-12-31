(()=>{
 function attach(){
  const source=document.querySelector('a.nav-item[href$="/library"]')
  if(!source)return
  let link=document.getElementById('catalog-nav')
  if(link && !!link.querySelector('span')===!!source.querySelector('span'))return
  link?.remove()
  link=source.cloneNode(true)
  link.id='catalog-nav'
  link.className='nav-item'
  link.removeAttribute('aria-current')
  link.href='/v2/data-management/index.html'
  link.title='数据管理'
  link.setAttribute('aria-label',link.title)
  const label=link.querySelector('span')
  if(label)label.textContent=link.title
  const icon=link.querySelector('svg')
  if(icon){icon.setAttribute('viewBox','0 0 24 24');icon.innerHTML='<ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14a9 3 0 0 0 18 0V5M3 12a9 3 0 0 0 18 0"/>'}
  source.after(link)
 }
 new MutationObserver(attach).observe(document.getElementById('app'),{subtree:true,childList:true})
 attach()
})()
