(() => {
    const root = document.body;
    const query = new URLSearchParams(location.search);
    const originals = new WeakMap();
    const imageAlts = new WeakMap();
    const currentPath = location.pathname.replace(/\/$/, '') || '/';
    const languageButtons = ['lang','crmLang','adminLang'].map(id => document.getElementById(id)).filter(Boolean);

    document.querySelectorAll('.siteHeader a[href], aside a[data-view]').forEach(link => {
        const path = new URL(link.href, location.origin).pathname;
        if (path === currentPath || (link.closest('.siteHeader nav') && path !== '/' && currentPath.startsWith(path + '/'))) {
            link.setAttribute('aria-current','page');
        }
    });

    function translate(lang) {
        document.documentElement.lang = lang;
        document.querySelectorAll('[data-en]').forEach(node => {
            if (!originals.has(node)) originals.set(node,node.textContent);
            node.textContent = lang === 'en' ? node.dataset.en : originals.get(node);
        });
        document.querySelectorAll('img[data-en-alt]').forEach(image => {
            if (!imageAlts.has(image)) imageAlts.set(image,image.alt);
            image.alt = lang === 'en' ? image.dataset.enAlt : imageAlts.get(image);
        });
        languageButtons.forEach(button => {
            button.textContent = lang === 'en' ? 'UA' : 'EN';
            button.setAttribute('aria-label',lang === 'en' ? 'Українська' : 'English');
        });
        document.querySelector('.siteHeader nav').setAttribute('aria-label',lang === 'en' ? 'Navigation' : 'Навігація');
    }

    function requireSignIn(expired = false) {
        const params = new URLSearchParams({next:currentPath});
        if (expired) params.set('expired','1');
        location.replace('/login?' + params);
    }

    function afterSignIn(fallback = '/crm') {
        const next = query.get('next');
        const allowed = new Set(['/crm','/crm/orders','/crm/clients','/crm/schedule','/crm/candidates','/crm/interviews']);
        location.assign(allowed.has(next) ? next : fallback);
    }

    function showWorkspace() {
        const status = document.getElementById('workspaceLoading');
        if (status) status.hidden = true;
    }

    window.sitePage = {name:root.dataset.page, view:root.dataset.view, job:Number(root.dataset.job),
        query, translate, requireSignIn, afterSignIn, showWorkspace};
})();
