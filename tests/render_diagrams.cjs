// Reuse an installed Mermaid Preview webview and local Chrome. No server or network.
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const { chromium } = require('playwright');
const root = path.resolve(__dirname, '..');
const docs = path.join(root, 'docs');
const ext = process.env.MERMAID_PREVIEW_DIR || path.join(os.homedir(), '.vscode', 'extensions',
    'vstirbu.vscode-mermaid-preview-2.2.2');
const bundle = path.resolve(ext, 'out/svelte/bundle.js');
const dest = path.resolve(root, 'build/verification/round2a/diagrams');
const publish = process.argv.includes('--publish');
const selected = new Set(['layers', 'borrow', 'loan_state', 'copy_batch', 'session_state']);
const reports = path.join(docs, '06_testing/evidence/round2a');
const diagrams = fs.readdirSync(docs, {recursive: true}).filter(f => f.endsWith('.mmd')).sort();
const required = ['function_structure','layers','p018_modules','er_diagram','auth_sequence',
    'session_state','borrow','loan_state','return','cancel','copy_batch','reader_account'];
if (!required.every(name => diagrams.some(file => path.basename(file,'.mmd') === name))) {
    throw Error('Missing required design view');
}
async function render(browser, file) {
    const name = path.basename(file, '.mmd');
    const src = fs.readFileSync(path.join(docs,file), 'utf8');
    if (src.includes(String.fromCharCode(96).repeat(3))) throw Error('Markdown fence in '+file);
    const page = await browser.newPage({viewport:{width:1800,height:1400},deviceScaleFactor:1.5});
    try {
        await page.route('**/*', route => route.abort());
        await page.setContent('<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><body><div id="app"></div></body></html>');
        await page.evaluate(() => {
            window.events = [];
            window.acquireVsCodeApi = () => ({
                postMessage: msg => window.events.push(msg), getState: () => null, setState() {}
            });
        });
        await page.addScriptTag({path:bundle});
        await page.waitForSelector('#mermaid-diagram',{state:'attached',timeout:6000});
        for (const validateOnly of [true,false]) {
            await page.evaluate(({content,validateOnly}) => window.postMessage({
                type:'update', content, validateOnly, currentTheme:'default',
                maxZoom:8, maxEdge:500, maxCharLength:50000, isFileChange:true
            },'*'),{content:src,validateOnly});
            const result=await page.waitForFunction(check => window.events.find(e =>
                e.type === 'error' || e.type === (check?'validationResult':'renderSuccess')),
                validateOnly,{timeout:12000});
            const event=await result.jsonValue();
            if(event.type==='error' || event.valid===false) throw Error(file+' '+event.message);
        }
        const svg=page.locator('svg#diagram-graph');
        const data=await svg.evaluate(async el => {
            await document.fonts.ready;
            const {width,height}=el.viewBox.baseVal;
            if (!(width>0 && height>0) || el.querySelector('.error-icon') || !el.textContent.trim())
                throw Error('Invalid SVG');
            el.style.width=width+'px'; el.style.height=height+'px';
            el.style.maxWidth='none'; el.style.display='block';
            const xml=new XMLSerializer().serializeToString(el);
            document.body.replaceChildren(el);
            document.body.style='margin:0;background:white';
            const rects=[...el.querySelectorAll('g.node')].map(n=>n.getBoundingClientRect());
            const overlaps=[];
            rects.forEach((r,i)=>rects.slice(0,i).forEach((p,j)=>{
                if (Math.min(r.right,p.right)-Math.max(r.left,p.left)>2 &&
                    Math.min(r.bottom,p.bottom)-Math.max(r.top,p.top)>2) overlaps.push([i,j]);
            }));
            const labels=[...el.querySelectorAll('foreignObject > div')];
            const clipped=labels.filter(n=>n.scrollWidth>n.clientWidth+3 || n.scrollHeight>n.clientHeight+3)
                .map(n=>n.textContent);
            return {xml,width,height,overlaps,clipped};
        });
        fs.writeFileSync(path.join(dest,name+'.svg'),data.xml);
        const png = await svg.screenshot({path:path.join(dest,name+'.png'),timeout:12000});
        console.log(file,'parse OK renderSuccess',Math.ceil(data.width)+'x'+Math.ceil(data.height),
            'node overlaps',data.overlaps.length,'label overflows',data.clipped.length);
        if (data.overlaps.length || data.clipped.length) throw Error(JSON.stringify([data.overlaps,data.clipped]));
        if (publish && selected.has(name)) fs.writeFileSync(path.join(reports,name+'.png'),png);
        if (publish && name==='er_diagram') fs.writeFileSync(path.join(docs,'03_database/er_diagram.png'),png);
    } finally {await page.close();}
}
(async()=>{
    fs.mkdirSync(dest,{recursive:true});
    if(publish) fs.mkdirSync(reports,{recursive:true});
    console.log('Mermaid Preview',JSON.parse(fs.readFileSync(path.join(ext,'package.json'))).version);
    const browser=await chromium.launch({channel:'chrome',headless:true});
    try {
        console.log('Headless Chrome',browser.version());
        let failed=0;
        for(const f of diagrams) {
            try {await render(browser,f);}
            catch(e){console.error(f,e.message);failed++;}
        }
        if(failed)throw Error(failed+' failures');
        console.log('DOC-02 PASS:',diagrams.length,'SVGs');
    } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
