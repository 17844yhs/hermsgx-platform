import sys, time, json
sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

def answer(text):
    payload = json.dumps(text, ensure_ascii=False)
    js("""(function(){var el=document.querySelector('textarea[placeholder="请回答上方问题..."]');
    if(!el) return 'no input';
    var s=Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set;
    s.call(el, %s); el.dispatchEvent(new Event('input',{bubbles:true})); return el.value.length;})()""" % payload)
    js("""Array.from(document.querySelectorAll('button')).find(b=>b.innerText.trim()==='确认').click()""")

answer("签了书面劳动合同，但公司一直没有给我缴纳社保。")
prev = 0
for i in range(40):
    time.sleep(3)
    t = js("document.body.innerText")
    streaming = js("""Array.from(document.querySelectorAll('button')).some(b=>b.innerText.trim()==='停止')""")
    has_interrupt = js("""!!document.querySelector('textarea[placeholder="请回答上方问题..."]')""")
    print(f"[{3*(i+1)}s] len={len(t)} delta={len(t)-prev} streaming={streaming} interrupt={has_interrupt}")
    prev = len(t)
    if not streaming and i >= 2:
        break
print("=== TAIL ===")
print(js("document.body.innerText")[-2000:])
