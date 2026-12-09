const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const i18n={uk:{online:'Онлайн',navServices:'Послуги',navOrder:'Замовити',login:'CRM вхід',eyebrow:'КИЇВ • ПРАЦЮЄМО ЩОДНЯ',hero:'Чистий простір.<br><em>Чиста голова.</em>',sub:'Розумне прибирання квартир та офісів із прозорою ціною, перевіреними командами та контролем якості.',calc:'Розрахувати вартість',reviews:'1 240 відгуків',quality:'розрахунок вартості',spaces:'статуси замовлень',servicesTitle:'Послуги без дрібного шрифту',calculator:'КАЛЬКУЛЯТОР',orderTitle:'Ваша чистота<br>за 60 секунд',orderSub:'Ціна оновлюється миттєво. Підтвердження — після заявки.',estimate:'Орієнтовно',service:'Послуга',area:'Площа, м²',extras:'Додатково',windows:'Вікна',oven:'Духовка',fridge:'Холодильник',eco:'Еко-засоби',name:"Ім'я",phone:'Телефон',date:'Дата і час',address:'Адреса',notes:'Коментар',submit:'Оформити замовлення',crmLogin:'Вхід до CRM',signIn:'Увійти',overview:'Огляд',orders:'Замовлення',clients:'Клієнти',logout:'Вийти'},en:{online:'Online',navServices:'Services',navOrder:'Book now',login:'CRM login',eyebrow:'KYIV • OPEN DAILY',hero:'Clean space.<br><em>Clear mind.</em>',sub:'Smart home and office cleaning with transparent pricing, verified teams and quality control.',calc:'Calculate price',reviews:'1,240 reviews',quality:'price estimate',spaces:'order status',servicesTitle:'Services with no fine print',calculator:'CALCULATOR',orderTitle:'Your clean space<br>in 60 seconds',orderSub:'The price updates instantly. We confirm after your request.',estimate:'Estimated',service:'Service',area:'Area, m²',extras:'Extras',windows:'Windows',oven:'Oven',fridge:'Fridge',eco:'Eco products',name:'Name',phone:'Phone',date:'Date and time',address:'Address',notes:'Notes',submit:'Place order',crmLogin:'CRM login',signIn:'Sign in',overview:'Overview',orders:'Orders',clients:'Clients',logout:'Log out'}};
let lang = localStorage.cfLang === 'en' ? 'en' : 'uk';
const demo = document.body.dataset.mode === 'demo';
let token = demo ? '' : sessionStorage.getItem('cfToken') || '';
let example;
let services = [];
let viewVersion = 0;
let quoteVersion = 0;
const tr = (uk, en) => lang === 'uk' ? uk : en;
const currency = value => new Intl.NumberFormat(lang, {style:'currency', currency:'UAH'}).format(value);
const escapeText = value => String(value ?? '').replace(/[&<>"']/g, char => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
}[char]));
const statuses = ['new','confirmed','in_progress','completed','cancelled'];
const glassCopy = {
    uk: {glassBefore:'До', glassAfter:'Після', glassCaption:'Посуньте повзунок, щоб порівняти кімнату до та після прибирання'},
    en: {glassBefore:'Before', glassAfter:'After', glassCaption:'Move the slider to compare the room before and after cleaning'},
};
const statusLabel = status => ({
    new:tr('Нове','New'), confirmed:tr('Підтверджено','Confirmed'),
    in_progress:tr('У роботі','In progress'), completed:tr('Виконано','Completed'),
    cancelled:tr('Скасовано','Cancelled')
})[status];

async function api(path, options = {}) {
    const response = await fetch('/api' + path, {
        ...options,
        headers: {'Content-Type':'application/json', ...(token ? {Authorization:'Bearer ' + token} : {})}
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
        if (response.status === 401 && token && path !== '/auth/login') {
            clearSession();
            if (sitePage.name === 'crm') sitePage.requireSignIn(true);
        }
        const messages = {
            401: tr('Перевірте email і пароль.','Check your email and password.'),
            403: tr('Дія недоступна.','This action is unavailable.'),
            404: tr('Запис не знайдено.','Record not found.'),
            422: tr('Перевірте заповнені поля.','Check the form fields.'),
            429: tr('Забагато спроб. Зачекайте хвилину.','Too many attempts. Please wait a minute.'),
        };
        const message = messages[response.status] || tr('Запит не виконано. Спробуйте знову.','Request failed. Please try again.');
        throw new Error(message);
    }
    return data;
}

function clearSession() {
    ++viewVersion;
    token = '';
    sessionStorage.removeItem('cfToken');
    $('#crm')?.classList.add('hidden');
    $('#crmContent')?.replaceChildren();
}

function translate() {
    sitePage.translate(lang);
    $$('[data-i]').forEach(node => {
        const key = node.dataset.i;
        node.innerHTML = i18n[lang][key] || glassCopy[lang][key] || node.innerHTML;
    });
    $$('.crm aside [data-view]').forEach(link => link.setAttribute('aria-label', i18n[lang][link.dataset.view]));
    $('.crmHome')?.setAttribute('aria-label', tr('На сайт CleanFlow', 'Return to CleanFlow website'));
    $('#logout')?.setAttribute('aria-label', i18n[lang].logout);
    if (demo && $('#orderForm')) $('[data-i="orderSub"]').textContent = tr(
        'Змініть параметри та перегляньте демозаявку з вигаданими контактами.',
        'Adjust your options and preview an order using fictional contact details.');
    if ($('#glassSlider')) updateGlass();
    if (services.length) renderServices();
    if (demo && example) renderDemoContact();
}

function renderServices() {
    const name = item => escapeText(tr(item.name_uk,item.name_en));
    const unit = item => item.unit === 'unit' ? tr('вікно','window') : 'm²';
    const select = $('#service');
    if (select) {
        const selected = select.value || sitePage.query.get('service');
        const firstRender = !select.options.length;
        select.replaceChildren(...services.map(item =>
            new Option(tr(item.name_uk,item.name_en) + ' · ' + currency(item.price_uah) + ' / ' + unit(item), item.id)
        ));
        if (services.some(item => String(item.id) === selected)) select.value = selected;
        if (firstRender && service()?.unit === 'unit') $('#area').value = '4';
        adjustQuantity();
    }
    const catalog = $('#serviceCards');
    if (!catalog) return;
    catalog.innerHTML = services.map((item, index) => `<article class="card">
        <div><span class="icon">${['✦','◌','⌁','▦'][index % 4]}</span><h3>${name(item)}</h3>
        <p>${tr('Інвентар і засоби входять у вартість.','Equipment and supplies are included.')}</p></div>
        <div class="cardFooter">
            <strong>${currency(item.price_uah)} / ${unit(item)}</strong>
            <div class="storyActions">
                <a class="serviceAction" href="/services/${item.id}">${tr('Що входить','What’s included')}</a>
                <a class="textAction" href="/order?service=${item.id}">${tr('Розрахувати','Get a quote')}</a>
            </div>
        </div>
    </article>`).join('');
}

const service = () => services.find(item => item.id === Number($('#service').value));
function adjustQuantity() {
    const windows = service()?.unit === 'unit';
    $('#area').min = windows ? '1' : '0.1';
    $('#area').step = windows ? '1' : '0.1';
    $('[data-i="area"]').textContent = windows ? tr('Кількість вікон','Number of windows') : i18n[lang].area;
    updateQuote();
}

function quoteInput() {
    return {
        service_id: Number($('#service').value),
        area: Number($('#area').value),
        extras: $$('#orderForm input[type=checkbox]:checked').map(item => item.value)
    };
}

async function updateQuote() {
    const version = ++quoteVersion;
    const display = $('#price');
    $('#orderMsg').textContent = '';
    $('#demoCrmLink').hidden = true;
    if (!service() || !$('#area').checkValidity()) {
        display.textContent = '—';
        return;
    }
    try {
        const quote = await api('/quote', {method:'POST', body:JSON.stringify(quoteInput())});
        if (version !== quoteVersion) return;
        const amount = currency(quote.total_uah);
        if (display.textContent !== amount) {
            display.textContent = amount;
            display.classList.remove('price-tick');
            requestAnimationFrame(() => display.classList.add('price-tick'));
        }
    } catch (error) {
        if (version === quoteVersion) {
            display.textContent = '—';
            $('#orderMsg').textContent = error.message;
        }
    }
}

function updateGlass() {
    const slider = $('#glassSlider');
    const revealed = 100 - slider.valueAsNumber;
    $('#glassView').style.setProperty('--split', slider.value + '%');
    slider.setAttribute('aria-valuetext', tr(`Показано ${revealed}% кадру після прибирання`, `Showing ${revealed}% of the after photo`));
}

$('#glassSlider')?.addEventListener('input', updateGlass);

function setDefaultDate() {
    const now = new Date();
    const localDateTime = date => new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0,16);
    $('#date').min = localDateTime(now);
    $('#date').value = localDateTime(new Date(now.getTime() + 86400000));
}

function renderDemoContact() {
    const {name, email, phone, address} = example.contact;
    const date = new Date(example.scheduled_at).toLocaleString(lang);
    $('#demoContact').textContent = [name, email, phone, address, date].join(' · ');
}

$('#loadDemo')?.addEventListener('click', () => {
    const {service_id, area, extras} = example.quote;
    $('#service').value = service_id;
    $('#area').value = area;
    $$('#orderForm input[type=checkbox]').forEach(box => { box.checked = extras.includes(box.value); });
    adjustQuantity();
});

function changeLanguage() {
    lang = lang === 'uk' ? 'en' : 'uk';
    localStorage.cfLang = lang;
    translate();
    if (sitePage.name === 'crm' && !$('#crm').classList.contains('hidden')) showView(sitePage.view);
}
$('#lang').addEventListener('click', changeLanguage);
$('#crmLang')?.addEventListener('click', changeLanguage);
$('#service')?.addEventListener('change', () => {
    $('#area').value = service()?.unit === 'unit' ? 4 : 50;
    adjustQuantity();
});
$('#area')?.addEventListener('input', updateQuote);
$$('#orderForm input[type=checkbox]').forEach(box => { box.onchange = updateQuote; });

$('#orderForm')?.addEventListener('submit', async event => {
    event.preventDefault();
    const form = event.currentTarget;
    const submit = form.querySelector('button[type=submit]');
    const version = ++quoteVersion;
    submit.disabled = true;
    try {
        if (demo) {
            const preview = await api('/demo/order-preview', {method:'POST', body:JSON.stringify(quoteInput())});
            if (version !== quoteVersion) return;
            const amount = currency(preview.total_uah);
            $('#price').textContent = amount;
            $('#orderMsg').textContent = tr(`Демозаявка · ${amount}. Дані не збережено.`,
                `Demo order · ${amount}. No data saved.`);
            $('#demoCrmLink').hidden = !preview.order_id;
            return;
        }
        const contact = Object.fromEntries(['name','email','phone','address'].map(key => [key, $('#' + key).value.trim()]));
        const order = await api('/orders', {method:'POST', body:JSON.stringify({
            ...quoteInput(),
            client:contact,
            scheduled_at:new Date($('#date').value).toISOString(),
            notes:$('#notes').value,
        })});
        if (version === quoteVersion) $('#price').textContent = currency(order.total_uah);
        $('#orderMsg').textContent = tr(`Замовлення №${order.id} створено. Сума ${currency(order.total_uah)}.`,
            `Order #${order.id} placed. Total ${currency(order.total_uah)}.`);
    } catch (error) {
        $('#orderMsg').textContent = error.message;
    } finally {
        submit.disabled = false;
    }
});

$('#loginForm')?.addEventListener('submit', async event => {
    event.preventDefault();
    try {
        const session = await api('/auth/login', {method:'POST', body:JSON.stringify({
            email:$('#loginEmail').value, password:$('#loginPassword').value
        })});
        token = session.token;
        await checkStaff(session.user);
        sessionStorage.setItem('cfToken', token);
        sitePage.afterSignIn();
    } catch (error) {
        $('#loginMsg').textContent = error.message;
    }
});
$('#logout')?.addEventListener('click', async () => {
    try {
        await api('/auth/logout', {method:'POST'});
        clearSession();
        location.assign('/');
    } catch (error) {
        $('#crmContent').textContent = error.message;
    }
});
async function checkStaff(account) {
    if (account.role === 'client') {
        await api('/auth/logout', {method:'POST'});
        clearSession();
        throw new Error(tr('Цей вхід призначений для працівників. Гостьова форма замовлення доступна на сайті.',
            'This sign-in is for staff. The public order form is available on the site.'));
    }
}

async function showView(view) {
    const version = ++viewVersion;
    $$('.crm aside [data-view]').forEach(button => button.classList.toggle('active', button.dataset.view === view));
    $('#viewTitle').textContent = i18n[lang][view];
    const content = $('#crmContent');
    content.textContent = tr('Завантаження…','Loading…');
    try {
        if (view === 'overview') {
            const {summary,monthly,statuses:counts} = await api('/analytics');
            if (version !== viewVersion) return;
            const max = Math.max(1, ...monthly.map(row => row.revenue_uah));
            content.innerHTML = `<div class="stats">
                <div class="stat"><span>${i18n[lang].orders}</span><b>${summary.orders}</b></div>
                <div class="stat"><span>${tr('Сума активних і виконаних замовлень','Value of active and completed orders')}</span><b>${currency(summary.revenue_uah)}</b></div>
                <div class="stat"><span>${tr('Середній чек','Average order')}</span><b>${currency(summary.avg_order_uah)}</b></div>
                <div class="stat"><span>${i18n[lang].clients}</span><b>${summary.clients}</b></div>
            </div><div class="panel"><h3>${tr('Сума замовлень за місяцями','Order value by month')}</h3>
                ${monthly.length ? `<div class="bars">${monthly.map(row =>
                    `<button type="button" class="bar" data-month="${row.month}" title="${currency(row.revenue_uah)}"
                        style="height:${Math.max(10,row.revenue_uah / max * 180)}px"><span>${row.month}</span></button>`
                ).join('')}</div><p class="chartDetail" id="chartDetail" role="status"></p>` : `<p>${tr('Даних поки немає.','No data yet.')}</p>`}
                <h3>${tr('Замовлення за статусом','Orders by status')}</h3>
                <p>${counts.map(row => `${statusLabel(row.label)} · ${row.value}`).join(' / ')}</p>
            </div>`;
            $$('.bar[data-month]').forEach(bar => {
                bar.onclick = () => {
                    const month = monthly.find(row => row.month === bar.dataset.month);
                    $('#chartDetail').textContent = month.month + ' · ' + currency(month.revenue_uah);
                };
            });
        } else {
            renderList(view, content, version);
        }
    } catch (error) {
        if (version === viewVersion) content.textContent = error.message;
    }
}

function renderList(view, content, version) {
    const orders = view === 'orders';
    const sample = demo && orders && sitePage.query.get('example') === '1';
    const filterLabel = tr('Пошук за ім’ям або email','Search by name or email');
    content.innerHTML = `${sample ? `<a class="textAction" href="/crm/orders">${tr('Показати всі замовлення','Show all orders')}</a>` : ''}
        <div class="toolbar"><input id="crmSearch" type="search" maxlength="120" aria-label="${filterLabel}" placeholder="${filterLabel}">
        ${orders ? `<select id="crmStatus" aria-label="${tr('Статус','Status')}"><option value="">${tr('Усі статуси','All statuses')}</option>
        ${statuses.map(status => `<option value="${status}">${statusLabel(status)}</option>`).join('')}</select>` : ''}
        </div><p id="listMessage" role="status"></p><div id="listRows" class="panel tableWrap"></div>`;
    const search = $('#crmSearch');
    const status = $('#crmStatus');
    const message = $('#listMessage');
    const table = $('#listRows');
    let request = 0;
    async function load() {
        const current = ++request;
        const params = new URLSearchParams({q:search.value});
        if (orders && status.value) params.set('status', status.value);
        if (sample) params.set('order_id', '1');
        try {
            const rows = await api('/' + view + '?' + params);
            if (current !== request || version !== viewVersion) return;
            const headings = orders
                ? ['ID',i18n[lang].clients,i18n[lang].service,i18n[lang].date,tr('Сума','Total'),tr('Статус','Status')]
                : [i18n[lang].name,tr('Контакти','Contact'),i18n[lang].orders,tr('Сума замовлень','Order value')];
            table.innerHTML = rows.length ? `<table><thead><tr>${headings.map(text => `<th>${text}</th>`).join('')}</tr></thead><tbody>
                ${rows.map(orders ? orderRow : clientRow).join('')}</tbody></table>` : tr('Записів не знайдено.','No records found.');
            table.querySelectorAll('select[data-id]').forEach(select => {
                const previous = select.value;
                select.onchange = async () => {
                    select.disabled = true;
                    try {
                        await api('/orders/' + select.dataset.id, {method:'PATCH',body:JSON.stringify({status:select.value})});
                        message.textContent = tr('Статус збережено.','Status saved.');
                        load();
                    } catch (error) {
                        select.value = previous;
                        message.textContent = error.message;
                    } finally {
                        select.disabled = false;
                    }
                };
            });
        } catch (error) {
            if (current === request && version === viewVersion) message.textContent = error.message;
        }
    }
    search.oninput = load;
    if (status) status.onchange = load;
    load();
}

function orderRow(order) {
    return `<tr><td>#${order.id}</td><td><b>${escapeText(order.client_name)}</b><br>${escapeText(order.email)}
        <br>${escapeText(order.address)}</td><td>${escapeText(tr(order.service_uk,order.service_en))}</td>
        <td>${new Date(order.scheduled_at).toLocaleString(lang)}</td><td>${currency(order.total_uah)}</td>
        <td>${demo ? statusLabel(order.status) : `<select aria-label="${tr('Статус','Status')}" data-id="${order.id}">${statuses.map(status =>
            `<option value="${status}" ${status === order.status ? 'selected' : ''}>${statusLabel(status)}</option>`
        ).join('')}</select>`}</td></tr>`;
}
function clientRow(client) {
    return `<tr><td><b>${escapeText(client.name)}</b><br>${escapeText(client.address)}</td>
        <td>${escapeText(client.email)}<br>${escapeText(client.phone)}</td>
        <td>${client.orders}</td><td>${currency(client.spent_uah)}</td></tr>`;
}

if ($('#date')) setDefaultDate();
translate();
if (sitePage.name === 'login' && sitePage.query.has('expired')) {
    $('#loginMsg').textContent = tr('Сесія завершилася. Увійдіть знову.','Your session expired. Please sign in again.');
}
if ($('#serviceCards') || $('#orderForm')) {
    Promise.all([api('/services'), demo && $('#orderForm') ? api('/demo/example') : null]).then(([catalog, sample]) => {
        services = catalog;
        renderServices();
        if (sample) {
            example = sample;
            renderDemoContact();
            $('#loadDemo').disabled = false;
            $('#previewDemo').disabled = false;
        }
    }).catch(error => {
        const output = $('#serviceCards') || $('#orderMsg');
        output.textContent = error.message;
    });
}
if (sitePage.name === 'crm') {
    const openWorkspace = () => {
        sitePage.showWorkspace();
        $('#crm').classList.remove('hidden');
        showView(sitePage.view);
    };
    if (demo) {
        $('#logout').hidden = true;
        openWorkspace();
    } else if (!token) sitePage.requireSignIn();
    else api('/auth/me').then(checkStaff).then(openWorkspace)
        .catch(error => { $('#workspaceLoading').textContent = error.message; });
}
