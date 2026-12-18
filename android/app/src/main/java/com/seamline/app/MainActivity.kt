package com.seamline.app

import android.annotation.SuppressLint
import android.app.Activity
import android.app.DownloadManager
import android.content.ActivityNotFoundException
import android.content.ContentValues
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import android.net.ConnectivityManager
import android.net.Network
import android.net.NetworkCapabilities
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.os.Handler
import android.os.Looper
import android.print.PrintAttributes
import android.print.PrintManager
import android.provider.MediaStore
import android.util.Base64
import android.view.View
import android.webkit.CookieManager
import android.webkit.MimeTypeMap
import android.webkit.RenderProcessGoneDetail
import android.webkit.URLUtil
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.ImageView
import android.widget.TextView
import androidx.activity.OnBackPressedCallback
import androidx.activity.SystemBarStyle
import androidx.activity.enableEdgeToEdge
import androidx.activity.result.contract.ActivityResultContracts
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.FileProvider
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.isVisible
import androidx.swiperefreshlayout.widget.SwipeRefreshLayout
import androidx.webkit.WebViewAssetLoader
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import com.google.android.material.button.MaterialButton
import com.google.android.material.progressindicator.LinearProgressIndicator
import com.google.android.material.snackbar.Snackbar
import org.json.JSONObject
import java.io.File
import java.util.concurrent.Executors

/**
 * Seamline for Android.
 *
 * Two ways to run, chosen when the APK is built:
 * - With no website address (SITE_URL empty), it opens the offline resume builder that ships
 *   inside the APK (offline/builder in the repo, served from assets/ at
 *   https://appassets.androidplatform.net). It needs no internet and no account; resumes stay on
 *   the phone, and "Save PDF" opens Android's print screen, where "Save as PDF" makes the file.
 * - With an address, it is the Seamline website in a fast, app-like window.
 *
 * What the app adds to the website:
 * - a splash screen, an app icon, and English or Bangla messages that follow the phone's language
 * - a friendly offline screen that reloads by itself when the internet comes back
 * - pull down to refresh (off on editing pages, so a pull can't throw away typing)
 * - downloads (PDF and Word) saved to the phone's Downloads, with an Open button
 * - file picking for imports (BibTeX)
 * - links to other sites, email and phone open in the phone's own apps
 *
 * The website knows it's inside the app from the "SeamlineAndroid" word in the User-Agent
 * (apps/core/context_processors.py): it hides Google sign-in, which Google blocks inside apps,
 * and loads static/js/app-bridge.js, which hands downloads to this app.
 */
class MainActivity : AppCompatActivity() {

    private enum class Problem { OFFLINE, ERROR }

    private lateinit var root: View
    private lateinit var web: WebView
    private lateinit var swipe: SwipeRefreshLayout
    private lateinit var progress: LinearProgressIndicator
    private lateinit var problemView: View
    private lateinit var backCallback: OnBackPressedCallback

    private val site: Uri? = BuildConfig.SITE_URL.takeIf { it.isNotBlank() }?.let(Uri::parse)
    /** True when the app runs the builder inside the APK instead of a website. */
    private val local = site == null
    private val home: Uri = site ?: Uri.parse(LOCAL_HOME)
    private val assetLoader by lazy {
        WebViewAssetLoader.Builder().addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this)).build()
    }
    private var splashUp = true
    private var mainFrameFailed = false
    private var shownProblem: Problem? = null
    private var fileCallback: ValueCallback<Array<Uri>>? = null
    private var networkCallback: ConnectivityManager.NetworkCallback? = null
    private val io = Executors.newSingleThreadExecutor()

    private val pickFiles = registerForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        fileCallback?.onReceiveValue(pickedUris(result.resultCode, result.data))
        fileCallback = null
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        val splash = installSplashScreen()
        enableEdgeToEdge(
            statusBarStyle = SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT),
            navigationBarStyle = SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT),
        )
        super.onCreate(savedInstanceState)
        splash.setKeepOnScreenCondition { splashUp }
        setContentView(R.layout.activity_main)

        root = findViewById(R.id.root)
        web = findViewById(R.id.web)
        swipe = findViewById(R.id.swipe)
        progress = findViewById(R.id.progress)
        problemView = findViewById(R.id.problem)
        findViewById<MaterialButton>(R.id.try_again).setOnClickListener { retry() }

        // Keep the page clear of the status bar, the navigation bar and the keyboard.
        ViewCompat.setOnApplyWindowInsetsListener(root) { view, insets ->
            val bars = insets.getInsets(WindowInsetsCompat.Type.systemBars() or WindowInsetsCompat.Type.displayCutout())
            val keyboard = insets.getInsets(WindowInsetsCompat.Type.ime())
            view.setPadding(bars.left, bars.top, bars.right, maxOf(bars.bottom, keyboard.bottom))
            WindowInsetsCompat.CONSUMED
        }

        swipe.setColorSchemeResources(R.color.primary)
        swipe.setOnChildScrollUpCallback { _, _ -> web.scrollY > 0 }
        swipe.setOnRefreshListener { retry() }

        backCallback = object : OnBackPressedCallback(local) {
            override fun handleOnBackPressed() {
                if (local) {
                    // The builder leaves the editor first; on its home screen, Back closes the app.
                    web.evaluateJavascript("window.seamlineBack ? window.seamlineBack() : false") { result ->
                        if (result != "true") {
                            isEnabled = false
                            onBackPressedDispatcher.onBackPressed()
                            isEnabled = true
                        }
                    }
                } else if (web.canGoBack()) {
                    web.goBack()
                }
            }
        }
        onBackPressedDispatcher.addCallback(this, backCallback)

        // Never leave the splash screen up for long, even on a very slow connection.
        Handler(Looper.getMainLooper()).postDelayed({ splashUp = false }, 4000)

        configureWeb()
        if (local) swipe.isEnabled = false
        if (local || savedInstanceState == null || web.restoreState(savedInstanceState) == null) {
            web.loadUrl(home.toString())
        }
    }

    @SuppressLint("SetJavaScriptEnabled")
    private fun configureWeb() {
        with(web.settings) {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            builtInZoomControls = false
            setSupportMultipleWindows(false)
            userAgentString = "$userAgentString SeamlineAndroid/${BuildConfig.VERSION_NAME}"
        }
        CookieManager.getInstance().apply {
            setAcceptCookie(true)
            setAcceptThirdPartyCookies(web, true) // the payment window (Paddle) needs its own cookies
        }

        // The page talks to the app only from Seamline's own address, and only from the main page.
        if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) {
            WebViewCompat.addWebMessageListener(web, "SeamlineAndroid", siteOrigins(home)) { _, message, _, isMainFrame, _ ->
                val data = message.data
                if (isMainFrame && data != null) onPageMessage(data)
            }
        }

        web.webViewClient = PageClient()
        web.webChromeClient = ChromeClient()
        web.setDownloadListener { url, userAgent, contentDisposition, mimeType, _ ->
            downloadWithManager(url, userAgent, contentDisposition, mimeType)
        }
    }

    // ------------------------------------------------------------------ pages

    private inner class PageClient : WebViewClient() {
        override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? {
            return if (local) assetLoader.shouldInterceptRequest(request.url) else null
        }

        override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
            val uri = request.url
            if (isOurs(uri)) return false
            openOutside(uri)
            return true
        }

        override fun onPageStarted(view: WebView, url: String, favicon: Bitmap?) {
            mainFrameFailed = false
            swipe.isEnabled = !local && canPullToRefresh(Uri.parse(url))
        }

        override fun onPageFinished(view: WebView, url: String) {
            swipe.isRefreshing = false
            if (!mainFrameFailed) hideProblem()
            splashUp = false
            CookieManager.getInstance().flush() // stay signed in after the app is closed
        }

        override fun doUpdateVisitedHistory(view: WebView, url: String?, isReload: Boolean) {
            backCallback.isEnabled = local || view.canGoBack()
        }

        override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
            if (!request.isForMainFrame) return
            mainFrameFailed = true
            showProblem(if (isOnline()) Problem.ERROR else Problem.OFFLINE)
        }

        override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
            // The phone ran out of memory for the page. Start fresh instead of crashing.
            recreate()
            return true
        }
    }

    private inner class ChromeClient : WebChromeClient() {
        override fun onProgressChanged(view: WebView, newProgress: Int) {
            progress.isVisible = newProgress < 100 && !swipe.isRefreshing
            progress.setProgressCompat(newProgress, true)
        }

        override fun onShowFileChooser(
            webView: WebView,
            callback: ValueCallback<Array<Uri>>,
            params: FileChooserParams,
        ): Boolean {
            fileCallback?.onReceiveValue(null)
            fileCallback = callback
            return try {
                pickFiles.launch(fileIntent(params))
                true
            } catch (e: ActivityNotFoundException) {
                fileCallback = null
                say(getString(R.string.no_file_picker))
                false
            }
        }
    }

    private fun isOurs(uri: Uri): Boolean {
        if (uri.scheme != "https") return false
        if (local) return uri.host == LOCAL_HOST
        val host = uri.host?.lowercase() ?: return false
        val bare = home.host!!.lowercase().removePrefix("www.")
        return host == bare || host == "www.$bare"
    }

    private fun siteOrigins(home: Uri): Set<String> {
        if (local) return setOf("https://$LOCAL_HOST")
        val bare = home.host!!.lowercase().removePrefix("www.")
        val port = if (home.port != -1) ":${home.port}" else ""
        return setOf("https://$bare$port", "https://www.$bare$port")
    }

    /** Pull to refresh only where a reload can't lose typing. */
    private fun canPullToRefresh(uri: Uri): Boolean {
        val path = uri.path ?: "/"
        val editing = listOf("/editor", "/cover-letters", "/jobs", "/accounts", "/publications", "/tailor")
        return editing.none { path.startsWith(it) }
    }

    private fun openOutside(uri: Uri) {
        try {
            val intent = if (uri.scheme == "intent") {
                Intent.parseUri(uri.toString(), Intent.URI_INTENT_SCHEME).apply {
                    // Only open apps by their link; never a named component a page picked.
                    component = null
                    selector = null
                    addCategory(Intent.CATEGORY_BROWSABLE)
                }
            } else {
                Intent(Intent.ACTION_VIEW, uri).addCategory(Intent.CATEGORY_BROWSABLE)
            }
            startActivity(intent)
        } catch (e: Exception) {
            say(getString(R.string.no_app_for_link))
        }
    }

    // ------------------------------------------------------------------ problems

    private fun showProblem(kind: Problem) {
        shownProblem = kind
        splashUp = false
        swipe.isRefreshing = false
        progress.isVisible = false
        val (title, body) = when (kind) {
            Problem.OFFLINE -> R.string.offline_title to R.string.offline_body
            Problem.ERROR -> R.string.error_title to R.string.error_body
        }
        findViewById<TextView>(R.id.problem_title).setText(title)
        findViewById<TextView>(R.id.problem_body).setText(body)
        findViewById<ImageView>(R.id.problem_icon).isVisible = kind == Problem.OFFLINE
        findViewById<MaterialButton>(R.id.try_again).isVisible = true
        problemView.isVisible = true
    }

    private fun hideProblem() {
        shownProblem = null
        problemView.isVisible = false
    }

    private fun retry() {
        val current = web.url?.let(Uri::parse)?.takeIf { isOurs(it) }
        web.loadUrl((current ?: home).toString())
    }

    private fun isOnline(): Boolean {
        val cm = getSystemService(ConnectivityManager::class.java) ?: return true
        val caps = cm.getNetworkCapabilities(cm.activeNetwork) ?: return false
        return caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
    }

    override fun onStart() {
        super.onStart()
        // Reload by itself when the phone comes back online.
        val cm = getSystemService(ConnectivityManager::class.java) ?: return
        val callback = object : ConnectivityManager.NetworkCallback() {
            override fun onAvailable(network: Network) {
                runOnUiThread { if (shownProblem == Problem.OFFLINE) retry() }
            }
        }
        try {
            cm.registerDefaultNetworkCallback(callback)
            networkCallback = callback
        } catch (e: Exception) {
            networkCallback = null
        }
    }

    override fun onStop() {
        networkCallback?.let { cb ->
            try {
                getSystemService(ConnectivityManager::class.java)?.unregisterNetworkCallback(cb)
            } catch (e: Exception) {
                // already gone
            }
        }
        networkCallback = null
        super.onStop()
    }

    // ------------------------------------------------------------------ files in

    private fun fileIntent(params: WebChromeClient.FileChooserParams): Intent {
        // Turn the page's accept list (".bib,.txt,text/plain") into types Android understands.
        // If any part has no known type (".bib"), allow every file so it can still be picked.
        val wanted = params.acceptTypes.orEmpty()
            .flatMap { it.split(',') }
            .map { it.trim().lowercase() }
            .filter { it.isNotEmpty() }
        val types = wanted.map { if (it.startsWith(".")) MimeTypeMap.getSingleton().getMimeTypeFromExtension(it.drop(1)) else it }
        return Intent(Intent.ACTION_GET_CONTENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "*/*"
            if (types.isNotEmpty() && types.none { it == null }) {
                putExtra(Intent.EXTRA_MIME_TYPES, types.filterNotNull().distinct().toTypedArray())
            }
            if (params.mode == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE) {
                putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true)
            }
        }
    }

    private fun pickedUris(resultCode: Int, data: Intent?): Array<Uri>? {
        if (resultCode != Activity.RESULT_OK || data == null) return null
        val clip = data.clipData
        if (clip != null && clip.itemCount > 0) return Array(clip.itemCount) { clip.getItemAt(it).uri }
        return data.data?.let { arrayOf(it) }
    }

    // ------------------------------------------------------------------ files out

    /** Messages from static/js/app-bridge.js (website) and offline/builder/app.js (builder). */
    private fun onPageMessage(data: String) {
        val message = try { JSONObject(data) } catch (e: Exception) { return }
        when (message.optString("type")) {
            "print" -> printPage(safeName(message.optString("title")))
            "started" -> say(getString(R.string.downloading))
            "failed" -> say(getString(R.string.download_failed))
            "save" -> {
                val name = safeName(message.optString("name"))
                val mime = message.optString("mime").ifBlank { "application/octet-stream" }
                val base64 = message.optString("data")
                io.execute { saveFile(name, mime, base64) }
            }
        }
    }

    private fun saveFile(name: String, mime: String, base64: String) {
        val saved: Uri? = try {
            if (base64.length > MAX_BASE64_CHARS) throw IllegalArgumentException("file too large")
            val bytes = Base64.decode(base64, Base64.DEFAULT)
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                val values = ContentValues().apply {
                    put(MediaStore.Downloads.DISPLAY_NAME, name)
                    put(MediaStore.Downloads.MIME_TYPE, mime)
                    put(MediaStore.Downloads.IS_PENDING, 1)
                }
                val item = contentResolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
                    ?: throw IllegalStateException("Downloads is not available")
                contentResolver.openOutputStream(item)!!.use { it.write(bytes) }
                values.clear()
                values.put(MediaStore.Downloads.IS_PENDING, 0)
                contentResolver.update(item, values, null, null)
                item
            } else {
                // Android 9 and older: the app's own Downloads folder needs no storage permission.
                val dir = getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS)
                    ?: throw IllegalStateException("storage is not available")
                val file = File(dir, name)
                file.writeBytes(bytes)
                FileProvider.getUriForFile(this, "$packageName.files", file)
            }
        } catch (e: Exception) {
            null
        }
        runOnUiThread {
            if (saved == null) {
                say(getString(R.string.download_failed))
            } else {
                val text = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) R.string.saved_to_downloads else R.string.saved_file
                say(getString(text, name), getString(R.string.open)) { openFile(saved, mime) }
            }
        }
    }

    /** Android's print screen for the page's print view; "Save as PDF" there makes the PDF. */
    private fun printPage(title: String) {
        val printer = getSystemService(PrintManager::class.java)
        if (printer == null) {
            say(getString(R.string.download_failed))
            return
        }
        val attributes = PrintAttributes.Builder()
            .setMediaSize(PrintAttributes.MediaSize.ISO_A4)
            .setColorMode(PrintAttributes.COLOR_MODE_COLOR)
            .setMinMargins(PrintAttributes.Margins.NO_MARGINS)
            .build()
        try {
            printer.print(title, web.createPrintDocumentAdapter(title), attributes)
        } catch (e: Exception) {
            say(getString(R.string.download_failed))
        }
    }

    private fun openFile(uri: Uri, mime: String) {
        val intent = Intent(Intent.ACTION_VIEW)
            .setDataAndType(uri, mime)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
        try {
            startActivity(intent)
        } catch (e: ActivityNotFoundException) {
            say(getString(R.string.no_app_to_open))
        }
    }

    /** For downloads the page didn't hand over itself: Android's own download manager, with the page's cookies. */
    private fun downloadWithManager(url: String, userAgent: String, contentDisposition: String?, mimeType: String?) {
        val uri = Uri.parse(url)
        if (!isOurs(uri)) {
            openOutside(uri)
            return
        }
        val name = safeName(URLUtil.guessFileName(url, contentDisposition, mimeType))
        try {
            val request = DownloadManager.Request(uri).apply {
                mimeType?.let { setMimeType(it) }
                CookieManager.getInstance().getCookie(url)?.let { addRequestHeader("Cookie", it) }
                addRequestHeader("User-Agent", userAgent)
                setTitle(name)
                setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                    setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name)
                } else {
                    setDestinationInExternalFilesDir(this@MainActivity, Environment.DIRECTORY_DOWNLOADS, name)
                }
            }
            getSystemService(DownloadManager::class.java)!!.enqueue(request)
            say(getString(R.string.downloading))
        } catch (e: Exception) {
            say(getString(R.string.download_failed))
        }
    }

    private fun safeName(raw: String): String {
        val cleaned = raw.replace(Regex("[\\\\/:*?\"<>|\\p{Cntrl}]"), "_").trim().trim('.')
        return cleaned.take(120).ifBlank { "seamline-download" }
    }

    private fun say(text: String, action: String? = null, onAction: (() -> Unit)? = null) {
        val bar = Snackbar.make(root, text, if (action != null) Snackbar.LENGTH_LONG else Snackbar.LENGTH_SHORT)
        if (action != null && onAction != null) bar.setAction(action) { onAction() }
        bar.show()
    }

    // ------------------------------------------------------------------ lifecycle

    override fun onSaveInstanceState(outState: Bundle) {
        super.onSaveInstanceState(outState)
        if (!local) web.saveState(outState)
    }

    override fun onResume() {
        super.onResume()
        web.onResume()
    }

    override fun onPause() {
        web.onPause()
        CookieManager.getInstance().flush()
        super.onPause()
    }

    override fun onDestroy() {
        io.shutdown()
        (web.parent as? android.view.ViewGroup)?.removeView(web)
        web.destroy()
        super.onDestroy()
    }

    private companion object {
        const val LOCAL_HOST = WebViewAssetLoader.DEFAULT_DOMAIN
        const val LOCAL_HOME = "https://$LOCAL_HOST/assets/builder/index.html"

        // About 25 MB of file. A resume PDF is well under 1 MB.
        const val MAX_BASE64_CHARS = 34_000_000
    }
}
