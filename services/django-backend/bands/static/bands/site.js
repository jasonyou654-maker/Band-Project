const root = document.getElementById("app");
const bootstrap = JSON.parse(document.getElementById("studio-data").textContent);
const navigation = new URLSearchParams(window.location.search);

async function request(url, body) {
  const cookie = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
  const options = body
    ? { method: "POST", body, headers: { "X-CSRFToken": cookie ? decodeURIComponent(cookie[1]) : "" } }
    : {};
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = new Error(data.error || "操作未完成，请重试。");
    error.status = response.status;
    throw error;
  }
  return data;
}

Vue.createApp({
  data() {
    return {
      ...bootstrap,
      saved: bootstrap.account_page ? navigation.get("tab") !== "uploads" :
        Boolean(bootstrap.user) && navigation.get("saved") === "1",
      mine: bootstrap.account_page && navigation.get("tab") === "uploads",
      scores: [], failedPreviews: new Set(), total: 0, page: 1, pages: 1, query: "", instrument: "",
      sort: "newest", loading: true, listError: "", notice: "",
      requestId: 0, searchTimer: null, mode: "login",
      publishAfterLogin: false, formError: "", busy: false,
    };
  },
  mounted() {
    if (this.band_login) { this.openAuth(); return; }
    this.loadScores();
    if (navigation.get("publish") === "1") this.openPublish();
    else if (navigation.get("login") === "1" && !this.user) this.openAuth();
  },
  watch: {
    query() {
      clearTimeout(this.searchTimer);
      this.searchTimer = setTimeout(() => this.loadScores(), 220);
    },
    instrument() { this.loadScores(); },
    sort() { this.loadScores(); },
  },
  methods: {
    listUrl(page) {
      const params = new URLSearchParams({
        q: this.query, instrument: this.instrument, sort: this.sort, page,
      });
      if (this.saved) params.set("saved", "1");
      if (this.mine) params.set("mine", "1");
      return root.dataset.scores + "?" + params;
    },
    async loadScores(page = 1) {
      clearTimeout(this.searchTimer);
      const requestId = ++this.requestId;
      this.loading = true;
      this.listError = "";
      try {
        const data = await request(this.listUrl(page));
        if (requestId === this.requestId) {
          this.scores = data.scores;
          this.total = data.total;
          this.pages = data.pages;
          this.page = data.page;
        }
      } catch {
        if (requestId === this.requestId) this.listError = "曲谱库暂时无法加载。";
      } finally {
        if (requestId === this.requestId) this.loading = false;
      }
    },
    showDialog(mode) {
      this.formError = "";
      this.mode = mode;
      if (!this.$refs.dialog.open) this.$refs.dialog.showModal();
    },
    openAuth(publishAfterLogin = false) {
      this.publishAfterLogin = publishAfterLogin;
      this.showDialog("login");
    },
    openPublish() {
      if (this.user) this.showDialog("publish");
      else this.openAuth(true);
    },
    closeDialog() {
      this.formError = "";
      this.publishAfterLogin = false;
      this.$refs.dialog.querySelector("form")?.reset();
    },
    async authenticate(event) {
      if (this.busy) return;
      this.busy = true;
      this.formError = "";
      const form = new FormData(event.currentTarget);
      const registering = this.mode === "register";
      if (!registering) form.set("password", form.get("password1"));
      try {
        const result = await request(registering ? root.dataset.register : root.dataset.login, form);
        this.user = result.user;
        if (navigation.get("login") === "1" && navigation.get("account") === "1") {
          window.location.assign("/account/");
          return;
        }
        if (this.band_login) {
          window.location.assign(root.dataset.bands);
          return;
        }
        const score = navigation.get("score");
        if (navigation.get("login") === "1" && /^[1-9][0-9]*$/.test(score || "")) {
          window.location.assign("/scores/" + score + "/");
          return;
        }
        if (this.publishAfterLogin && this.$refs.dialog.open) this.showDialog("publish");
        else this.$refs.dialog.close();
      } catch (error) {
        this.formError = error.message;
      } finally {
        this.busy = false;
      }
    },
    async signOut() {
      try {
        this.user = (await request(root.dataset.logout, new FormData())).user;
        if (this.account_page || this.saved) { window.location.assign(root.dataset.library + "#scores"); return; }
        this.notice = "已退出登录。";
      } catch (error) {
        this.notice = error.message;
      }
    },
    async publish(event) {
      if (this.busy) return;
      const form = new FormData(event.currentTarget);
      if (form.get("file").size > 10 * 1024 * 1024) {
        this.formError = "曲谱文件不能超过 10 MB。";
        return;
      }
      this.busy = true;
      this.formError = "";
      try {
        const { score } = await request(root.dataset.scores, form);
        this.$refs.dialog.close();
        this.query = "";
        this.instrument = "";
        this.sort = "newest";
        if (this.saved) { window.location.assign(score.detail_url); return; }
        this.notice = "已发布《" + score.title + "》。";
        await this.$nextTick();
        await this.loadScores();
        document.getElementById("scores").scrollIntoView();
      } catch (error) {
        if (error.status === 401) {
          this.user = null;
          this.openAuth(true);
        }
        this.formError = error.message;
      } finally {
        this.busy = false;
      }
    },
  },
}).directive("score-notation", {
  mounted(host, { value: score }) {
    const status = document.createElement("span");
    status.className = "score-preview-status";
    status.textContent = "正在加载谱面…";
    host.replaceChildren(status);
    const observer = new IntersectionObserver(async ([entry]) => {
      if (!entry.isIntersecting) return;
      observer.disconnect();
      try {
        await loadScoreRenderer(root.dataset.notation);
        if (!host.isConnected) return;
        status.remove();
        await renderScoreNotation(host, score.preview_url, score.format, { thumbnail: true });
      } catch {
        status.textContent = "暂时无法加载谱面";
        host.replaceChildren(status);
      }
    }, { rootMargin: "160px" });
    observer.observe(host);
    host.stopPreview = () => observer.disconnect();
  },
  unmounted(host) {
    host.stopPreview();
  },
}).mount(root);
