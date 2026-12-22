// Claude usage in the panel. Data comes from server.py, which this starts when it isn't running.
const Applet = imports.ui.applet;
const PopupMenu = imports.ui.popupMenu;
const {Clutter, Gio, GLib, Pango, Soup, St} = imports.gi;
const Mainloop = imports.mainloop;

const URL = 'http://localhost:8787/status';
const SERVER = '@SERVER@'; // filled in by install.sh
const NAMES = {five_hour: ['5-hour limit', '5h'], seven_day: ['Weekly limit', 'Week']};
const BAR = 262; // width of the details, in px

const colour = used => used >= 90 ? '#e5484d' : used >= 75 ? '#e0a526' : '#d97757';
const short = n => n < 1000 ? String(n) : Math.round(n / 1000) + 'K';
const ago = s => s < 3600 ? `${Math.floor(s / 60)}m` : s < 86400 ? `${Math.floor(s / 3600)}h` : `${Math.floor(s / 86400)}d`;

function label(text, cls) {
    const l = new St.Label({text, style_class: cls, y_align: Clutter.ActorAlign.CENTER});
    l.clutter_text.ellipsize = Pango.EllipsizeMode.END;
    return l;
}
function row(left, right) {
    const r = new St.BoxLayout({style_class: 'claude-row'});
    r.add(left, {expand: true, x_fill: true, y_fill: false});
    right.clutter_text.ellipsize = Pango.EllipsizeMode.NONE;
    r.add(right, {y_fill: false});
    return r;
}
function item(...rows) {
    const b = new St.BoxLayout({vertical: true, style_class: 'claude-item'});
    rows.forEach(r => b.add(r));
    return b;
}
function bar(used) {
    const track = new St.BoxLayout({style_class: 'claude-track', style: `width: ${BAR}px;`});
    if (used > 0)
        track.add(new St.Bin({style_class: 'claude-fill',
            style: `width: ${Math.max(3, Math.round(BAR * used / 100))}px; background-color: ${colour(used)};`}));
    return track;
}

class ClaudeUsage extends Applet.TextApplet {
    constructor(metadata, orientation, panelHeight, instanceId) {
        super(orientation, panelHeight, instanceId);
        this.data = null;
        this.timer = 0;
        this.removed = false;
        this.startedAt = 0;
        this.cancel = new Gio.Cancellable();
        this.http = new Soup.Session({timeout: 5});
        this._applet_label.add_style_class_name('claude-label');
        this.set_applet_label('Claude');
        this.set_applet_tooltip('Claude usage');

        this.menuManager = new PopupMenu.PopupMenuManager(this);
        this.menu = new Applet.AppletPopupMenu(this, orientation);
        this.menuManager.addMenu(this.menu);
        const panel = new St.BoxLayout({vertical: true, style_class: 'claude-panel', style: `width: ${BAR}px;`});
        panel.add(label('Claude usage', 'claude-head'));
        this.list = new St.BoxLayout({vertical: true, style_class: 'claude-list'});
        const scroll = new St.ScrollView({style_class: 'claude-scroll', style: 'padding: 0; margin: 0;',
            hscrollbar_policy: St.PolicyType.NEVER, vscrollbar_policy: St.PolicyType.AUTOMATIC});
        scroll.add_actor(this.list);
        panel.add(scroll);
        this.menu.box.add(panel);
        // Hide the theme's square menu box, so only the rounded panel shows.
        const clear = 'background-color: transparent; background-image: none; background-gradient-direction: none; ' +
            'border: 0px solid transparent; border-image: none; box-shadow: none;';
        this.menu.box.set_style(clear);
        this.menu.connect('open-state-changed', (_, open) => { if (open) this.poll(); });
        this.poll();
    }

    on_applet_clicked() {
        if (!this.menu.isOpen) this.fillList();
        this.menu.toggle();
    }

    on_applet_removed_from_panel() {
        this.removed = true;
        if (this.timer) Mainloop.source_remove(this.timer);
        this.timer = 0;
        this.cancel.cancel();
        this.menu.destroy();
    }

    poll() {
        if (this.timer) Mainloop.source_remove(this.timer);
        // Also the retry if a request never answers; quicker while the details are open.
        this.timer = Mainloop.timeout_add_seconds(this.menu.isOpen ? 2 : 10, () => {
            this.timer = 0;
            this.poll();
            return false;
        });
        const msg = Soup.Message.new('GET', URL);
        this.http.send_and_read_async(msg, GLib.PRIORITY_DEFAULT, this.cancel, (http, res) => {
            let data = null;
            try {
                const bytes = http.send_and_read_finish(res);
                if (msg.get_status() === 200) data = JSON.parse(new TextDecoder().decode(bytes.get_data()));
            } catch (e) { /* offline: handled below */ }
            if (this.removed) return;
            this.data = data;
            if (!data) this.startServer();
            this.showLabel();
            if (this.menu.isOpen) this.fillList();
        });
    }

    startServer() {
        const now = Date.now();
        if (now - this.startedAt < 30000) return;
        this.startedAt = now;
        try {
            Gio.Subprocess.new(['setsid', '-f', 'python3', SERVER],
                Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE);
        } catch (e) { global.logError(e); }
    }

    // The limits known right now. One whose reset time has passed counts as unused.
    limits() {
        const all = (this.data && this.data.limits) || {}, now = Date.now() / 1000;
        return Object.keys(NAMES).filter(k => all[k] && all[k].used_percentage != null).map(k => {
            const resets = all[k].resets_at, over = !!resets && resets <= now;
            const used = over ? 0 : Math.min(100, Math.round(all[k].used_percentage));
            return {key: k, name: NAMES[k][0], tag: NAMES[k][1], resets, over, used, age: now - all.captured_at};
        });
    }

    showLabel() {
        const limits = this.limits();
        this.set_applet_label(limits.length ? limits.map(l => `${l.tag} ${100 - l.used}%`).join('  ') : 'Claude');
        const crit = limits.some(l => l.used >= 90);
        this._applet_label.remove_style_class_name(crit ? 'claude-label' : 'claude-label-crit');
        this._applet_label.add_style_class_name(crit ? 'claude-label-crit' : 'claude-label');
        this.set_applet_tooltip(!this.data ? 'Claude usage: starting…' : limits.length
            ? limits.map(l => `${l.name}: ${100 - l.used}% left`).join('\n') : 'Limits appear after the next Claude Code reply');
    }

    fillList() {
        this.list.destroy_all_children();
        if (!this.data) return this.list.add(label('Starting the usage server…', 'claude-muted'));
        const limits = this.limits();
        if (!limits.length) this.list.add(label('Limits appear after the next reply', 'claude-muted'));
        for (const l of limits) {
            const when = l.resets && new Date(l.resets * 1000).toLocaleString('en',
                Object.assign({hour: 'numeric', minute: '2-digit'}, l.key === 'seven_day' ? {weekday: 'short'} : {}));
            this.list.add(item(
                row(label(l.name, 'claude-name'), label(l.over ? 'Reset' : `${100 - l.used}% left`, 'claude-big')),
                bar(l.used),
                row(label(l.over ? 'Updates on next reply' : when ? `Resets ${when}` : '', 'claude-muted'),
                    label(l.over ? '' : `${l.used}% used` + (l.age > 600 ? ` · ${ago(l.age)} ago` : ''), 'claude-muted'))));
        }
        const sessions = this.data.sessions || [];
        this.list.add(row(label(`${sessions.length} open session${sessions.length === 1 ? '' : 's'}`, 'claude-name'),
            label(`${sessions.filter(s => s.status === 'busy').length} working`, 'claude-muted')));
        for (const s of sessions) {
            const pct = s.tokens != null && s.limit ? Math.min(100, Math.round(s.tokens / s.limit * 100)) : null;
            const size = s.tokens == null ? 'No replies yet' : short(s.tokens) + (s.limit ? ` of ${short(s.limit)}` : ' tokens') + ' context';
            const status = s.status === 'busy' ? '● Working' : s.status ? s.status[0].toUpperCase() + s.status.slice(1) : '';
            this.list.add(item(
                row(label(s.name, 'claude-text'), label(pct == null ? '–' : (s.estimated ? '~' : '') + pct + '%', 'claude-name')),
                bar(pct || 0),
                row(label(size, 'claude-muted'), label((s.app ? 'App · ' : '') + status, 'claude-muted'))));
        }
    }
}

function main(metadata, orientation, panelHeight, instanceId) {
    return new ClaudeUsage(metadata, orientation, panelHeight, instanceId);
}
