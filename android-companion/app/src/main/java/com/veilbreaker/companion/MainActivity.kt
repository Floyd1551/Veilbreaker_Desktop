package com.veilbreaker.companion

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.text.Editable
import android.text.TextWatcher
import android.os.*
import android.hardware.usb.UsbManager
import android.net.ConnectivityManager
import android.telephony.*
import android.util.AtomicFile
import android.util.TypedValue
import android.view.Gravity
import android.view.View
import android.widget.*
import org.json.JSONObject
import java.time.Instant

/** Explicit foreground equipment connection and bounded captures. */
class MainActivity : Activity() {
    private val handler=Handler(Looper.getMainLooper())
    private lateinit var status: TextView
    private lateinit var inputReadiness: TextView
    private lateinit var preview: TextView
    private lateinit var cellularVisuals: CellularVisuals
    private lateinit var cellInventory: CellInventoryWorkspace
    private lateinit var liveDashboard: LiveDashboard
    private lateinit var surveyWorkspace: SurveyWorkspace
    private lateinit var engineeringTools: EngineeringToolsWorkspace
    private var showToolsTab: (Int) -> Unit = {}
    private val storeReader = java.util.concurrent.Executors.newSingleThreadExecutor()
    private var homeReads = 0
    private var projectReads = 0
    private var firstStart = true
    private lateinit var captureArchive: CaptureArchiveWorkspace
    private lateinit var projectsWorkspace: ProjectsWorkspace
    private lateinit var networkTestWorkspace: NetworkTestWorkspace
    private lateinit var detailsButton: Button
    private lateinit var rawButton: Button
    private lateinit var usbStatus: TextView
    private lateinit var subscriptions: Spinner
    private lateinit var cellConnectionWorkspace: CellConnectionWorkspace
    private lateinit var liveCellWorkspace: LiveCellWorkspace
    private lateinit var cellularChoice: CheckBox
    private lateinit var locationChoice: CheckBox
    private lateinit var captureButton: Button
    private lateinit var savedCapturePanel: SavedCapturePanel
    private lateinit var browseCellsButton: Button
    private lateinit var stopUsbButton: Button
    private lateinit var connectButton: Button
    private lateinit var cellularCaptureReadiness: TextView
    private lateinit var exportButton: Button
    private lateinit var pdfButton: Button
    private lateinit var reportStatus: TextView
    private lateinit var captureExportStatus: TextView
    private lateinit var captureExportRetry: Button
    private lateinit var captureExportDiscard: Button
    private lateinit var captureDocumentExport: CaptureDocumentExport
    private lateinit var reportSummary: TextView
    private lateinit var wifiButton: Button
    private lateinit var projectSurveys: LinearLayout
    private lateinit var projectWalks: LinearLayout
    private lateinit var projectWalkButton: Button
    private lateinit var wifiConnectionCard: WifiConnectionCard
    private lateinit var gpsButton: Button
    private lateinit var walkButton: Button
    private lateinit var location: PhoneLocation
    private var choices: List<SubscriptionInfo> = emptyList()
    private var generation=0
    private var pending=false
    private var pendingSnapshotCompletion: ((Result<JSONObject>) -> Unit)? = null
    private var connection: UsbConnection?=null
    private var endpoint: LoopbackEndpoint?=null
    private var capture: JSONObject?=null
    private var shownCaptureTime: String?=null
    private var captureShownBefore=false
    private val pages = mutableMapOf<Destination, View>()
    private val navItems = mutableListOf<LinearLayout>()
    private val navLabels = mutableListOf<TextView>()
    private val navIcons = mutableListOf<ImageView>()
    private val analyzeSections = mutableListOf<View>()
    private val analyzeTabs = mutableListOf<TextView>()
    private lateinit var analyzeScroll: ScrollView
    private var analyzeModule = AnalyzeModule.CELLULAR
    private var currentPage = Destination.HOME
    private var previewMode="summary"
    private var reportOptionsOpen=false
    private val channelPlan by lazy { JSONObject(assets.open("channel-bands.json").bufferedReader().use { it.readText() }) }
    private val permissions=arrayOf(Manifest.permission.READ_PHONE_STATE,Manifest.permission.ACCESS_COARSE_LOCATION,Manifest.permission.ACCESS_FINE_LOCATION)
    private fun dp(n:Int)=(n*resources.displayMetrics.density).toInt()
    private fun background(color:String)=GradientDrawable().apply { setColor(Color.parseColor(color)); cornerRadius=dp(14).toFloat() }

    private fun showPage(page: Destination) {
        if(currentPage==Destination.ANALYZE && page!=Destination.ANALYZE && ::networkTestWorkspace.isInitialized) networkTestWorkspace.cancel()
        if(currentPage==Destination.ANALYZE && page!=Destination.ANALYZE && ::liveCellWorkspace.isInitialized) liveCellWorkspace.stop()
        currentPage=page
        pages.forEach { (destination, view) -> view.visibility=if(destination==page) View.VISIBLE else View.GONE }
        navItems.forEachIndexed { index, item ->
            val selected=index==page.ordinal
            item.background=background(if(selected) "#123e4a" else "#0b1921")
            navLabels[index].setTextColor(Color.parseColor(if(selected) "#77e6ef" else "#b0c1ca"))
            navIcons[index].setColorFilter(Color.parseColor(if(selected) "#77e6ef" else "#b0c1ca"))
            item.isSelected=selected
            item.contentDescription=navLabels[index].text.toString() + if(selected) ", selected" else ""
        }
        if(page==Destination.SURVEY) surveyWorkspace.refresh()
        if(page==Destination.HOME) feedHome()
        if(page==Destination.PROJECTS) reloadProjects()
    }

    /** Shows Tools › Calculate with a calculator filled from saved evidence. */
    private fun openTool(link: ToolLink) {
        showPage(Destination.TOOLS); showToolsTab(0); engineeringTools.open(link)
    }

    /** Reads the projects and the saved surveys and walks for Projects; unreadable storage is said, not hidden. */
    private fun reloadProjects() {
        if (!::projectSurveys.isInitialized) return
        val read=++projectReads
        readStores {
            val snapshot=runCatching { ProjectsWorkspace.Snapshot.read(this) }
            ({ if (read==projectReads) snapshot.fold(projectsWorkspace::show) { projectsWorkspace.readFailed("Saved projects could not be read.") } })
        }
        readStores {
            val surveyRows=runCatching { ProjectsLibrary.surveyRows(MobileSurveyStore(this).list()) }.getOrElse { listOf("Saved surveys could not be read.") }
            val walkRows=runCatching { ProjectsLibrary.walkRows(WalkSessionStore(this).list()) }.getOrElse { listOf("Saved walk sessions could not be read.") }
            ({ if (read==projectReads) for ((holder,rows) in listOf(projectSurveys to surveyRows, projectWalks to walkRows)) {
                holder.removeAllViews()
                rows.forEach { row -> holder.addView(TextView(this).apply { text=row;textSize=13f;setTextColor(Color.parseColor("#b4c8d1"));setPadding(0,dp(4),0,dp(6)) }) }
            } })
        }
    }

    /** Saved stores can hold 64 MiB and share a lock with survey writes, so they are read on a worker. */
    private fun readStores(read: () -> (() -> Unit)) {
        if (storeReader.isShutdown) return
        storeReader.execute {
            val show=read()
            runOnUiThread { if (!isDestroyed) show() }
        }
    }

    /** Home shows stored files and the phone's own reports. It makes no cell-info or network request. */
    private fun feedHome() {
        if (!::liveDashboard.isInitialized) return
        val manager=getSystemService(ConnectivityManager::class.java)
        runCatching { manager?.activeNetwork?.let { NetworkInventoryWorkspace.read(manager,it,it) } }
            .onSuccess(liveDashboard::showNetwork).onFailure { liveDashboard.showNetworkUnavailable() }
        feedEquipment()
        val read=++homeReads
        readStores {
            val surveys=runCatching { MobileSurveyStore(this).list() }.getOrNull()
            val walks=runCatching { WalkSessionStore(this).list() }.getOrNull()
            val archived=runCatching { MobileCaptureArchiveStore(this).list().size }.getOrNull()
            ({ if (read==homeReads) { liveDashboard.showSurveys(surveys,walks);liveDashboard.showArchiveCount(archived) } })
        }
    }
    private fun feedEquipment() {
        if (!::liveDashboard.isInitialized) return
        liveDashboard.showEquipment(connection!=null, runCatching { getSystemService(UsbManager::class.java)?.deviceList?.size ?: 0 }.getOrDefault(0))
    }

    private fun showModule(module: AnalyzeModule) {
        val index=module.ordinal
        if (index !in analyzeSections.indices) return
        if (analyzeModule==AnalyzeModule.NETWORK && module!=AnalyzeModule.NETWORK && ::networkTestWorkspace.isInitialized) networkTestWorkspace.cancel()
        if (analyzeModule==AnalyzeModule.CELLULAR && module!=AnalyzeModule.CELLULAR && ::liveCellWorkspace.isInitialized) liveCellWorkspace.stop()
        analyzeModule=module
        analyzeSections.forEachIndexed { i, view -> view.visibility=if(i==index) View.VISIBLE else View.GONE }
        analyzeTabs.forEachIndexed { i, tab ->
            val selected=i==index
            tab.background=background(if(selected) "#28505b" else "#172c38")
            tab.setTextColor(Color.parseColor(if(selected) "#f1fbfb" else "#b6c9d1"))
            tab.isSelected=selected
            tab.contentDescription=tab.text.toString()+" module"+if(selected) ", selected" else ""
        }
        if (::analyzeScroll.isInitialized) analyzeScroll.scrollTo(0,0)
    }

    private fun externalActionsEnabled() = WorkspaceNavigation.canOpenExternal(connection!=null,pending)
    private fun openWifi() { if(externalActionsEnabled()) startActivity(Intent(this,WifiSnapshotActivity::class.java)) }
    private fun openGps() { if(externalActionsEnabled()) startActivity(Intent(this,GpsMapActivity::class.java)) }
    private fun syncExternalActions() {
        val enabled=externalActionsEnabled()
        wifiButton.isEnabled=enabled;gpsButton.isEnabled=enabled;walkButton.isEnabled=enabled
        if(::projectWalkButton.isInitialized) projectWalkButton.isEnabled=enabled
        if(::projectsWorkspace.isInitialized) projectsWorkspace.setExternalEnabled(enabled)
        if(::liveCellWorkspace.isInitialized) liveCellWorkspace.setCollectionBlocked(!enabled || !cellularChoice.isChecked)
        liveDashboard.setNavigationEnabled(enabled);surveyWorkspace.setExternalActionsEnabled(enabled)
        val exportAvailable = !::captureDocumentExport.isInitialized || (!captureDocumentExport.busy && !captureDocumentExport.hasPending)
        if (::captureArchive.isInitialized) captureArchive.setExternalEnabled(enabled && exportAvailable)
        exportButton.isEnabled=enabled && capture!=null && exportAvailable;pdfButton.isEnabled=enabled && capture!=null && exportAvailable
        updateCaptureExportControls()
    }

    private fun updateCaptureExportControls() {
        if (!::captureDocumentExport.isInitialized || !::captureExportStatus.isInitialized || !::captureExportRetry.isInitialized || !::captureExportDiscard.isInitialized) return
        captureExportStatus.text = if (captureDocumentExport.hasPending)
            listOf(captureDocumentExport.message, captureDocumentExport.pendingDescription).filter { it.isNotBlank() }.joinToString("\n")
        else captureDocumentExport.message
        captureExportStatus.visibility = if (captureExportStatus.text.isBlank()) View.GONE else View.VISIBLE
        captureExportRetry.visibility = if (captureDocumentExport.hasPending) View.VISIBLE else View.GONE
        captureExportRetry.text = captureDocumentExport.retryText
        captureExportDiscard.visibility = if (captureDocumentExport.hasPending) View.VISIBLE else View.GONE
        captureExportRetry.isEnabled = externalActionsEnabled() && !captureDocumentExport.busy && captureDocumentExport.canRetry
        captureExportDiscard.isEnabled = !captureDocumentExport.busy
        val canStart = externalActionsEnabled() && !captureDocumentExport.busy && !captureDocumentExport.hasPending
        if (::exportButton.isInitialized) exportButton.isEnabled = canStart && capture != null
        if (::pdfButton.isInitialized) pdfButton.isEnabled = canStart && capture != null
        if (::captureArchive.isInitialized) captureArchive.setExternalEnabled(canStart)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putString("destination",currentPage.name)
        outState.putString("analyze_module",analyzeModule.name)
        outState.putBoolean("report_options_open",reportOptionsOpen)
        outState.putString("report_preview_mode",previewMode)
        outState.putBoolean("cellular_input",cellularChoice.isChecked)
        outState.putBoolean("location_input",locationChoice.isChecked)
        if (::captureDocumentExport.isInitialized) captureDocumentExport.saveState(outState)
        if (::surveyWorkspace.isInitialized) outState.putBundle("survey_workspace", surveyWorkspace.saveState())
        if (::projectsWorkspace.isInitialized) projectsWorkspace.saveState(outState)
        choices.getOrNull(subscriptions.selectedItemPosition-1)?.subscriptionId?.let { outState.putInt("selected_subscription_id",it) }
        super.onSaveInstanceState(outState)
    }

    @Deprecated("Android back dispatch")
    override fun onBackPressed() {
        if (currentPage == Destination.TOOLS && ::engineeringTools.isInitialized &&
            engineeringTools.isShown && engineeringTools.closeDetail()) return
        super.onBackPressed()
    }

    override fun onCreate(state:Bundle?) {
        setTheme(android.R.style.Theme_Material_NoActionBar)
        super.onCreate(state)
        location=PhoneLocation(this)
        window.statusBarColor=Color.parseColor("#09141f")
        window.navigationBarColor=Color.parseColor("#09141f")
        val shell=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL;setBackgroundColor(Color.parseColor("#09141f")) }
        setContentView(shell)
        SystemBarInsets.apply(shell)
        val header=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL;gravity=Gravity.CENTER_VERTICAL;setPadding(dp(14),dp(7),dp(14),dp(7));setBackgroundColor(Color.parseColor("#0a171e")) }
        header.addView(ImageView(this).apply { setImageResource(R.drawable.ic_launcher_foreground);contentDescription=null },LinearLayout.LayoutParams(dp(38),dp(38)))
        val branding=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL }
        branding.addView(TextView(this).apply { text="VEILBREAKER";textSize=16f;letterSpacing=0.04f;setTypeface(null,Typeface.BOLD);setTextColor(Color.parseColor("#edf5f8")) })
        val installedVersion=runCatching { packageManager.getPackageInfo(packageName,0).versionName }.getOrNull() ?: "unknown"
        branding.addView(TextView(this).apply { text=AppIdentity.headerSubtitle(installedVersion);textSize=10f;setTextColor(Color.parseColor("#b2c7ce")) })
        fun showAbout() { AlertDialog.Builder(this).setTitle("About ${AppIdentity.PRODUCT}").setMessage(AppIdentity.aboutText(installedVersion)).setPositiveButton("Close", null).show() }
        branding.apply { isClickable=true;isFocusable=true;minimumHeight=dp(48);gravity=Gravity.CENTER_VERTICAL;contentDescription="${AppIdentity.PRODUCT} $installedVersion. About and licences.";setPadding(dp(10),0,dp(10),0);setOnClickListener { showAbout() } }
        header.addView(branding);shell.addView(header)
        val content=FrameLayout(this)
        shell.addView(content,LinearLayout.LayoutParams(-1,0,1f))
        fun text(parent:LinearLayout,value:String,size:Float=14f)=TextView(this).apply {
            text=value;textSize=size;setTextColor(Color.parseColor("#b4c8d1"));setPadding(0,dp(4),0,dp(6));parent.addView(this)
        }
        fun page(destination:Destination, title:String, description:String, scrollable:Boolean=true):LinearLayout {
            val body=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL;setPadding(dp(16),dp(12),dp(16),dp(12)) }
            val screen: View = if(scrollable) ScrollView(this).apply { isFillViewport=true;addView(body) } else body
            content.addView(screen);pages[destination]=screen
            text(body,title,23f).apply { setTypeface(null,Typeface.BOLD);setTextColor(Color.parseColor("#edf5f8")) }
            text(body,description,13f)
            return body
        }
        fun card(parent:LinearLayout,title:String):LinearLayout {
            val box=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL;setPadding(dp(16),dp(14),dp(16),dp(16));background=GradientDrawable().apply { setColor(Color.parseColor("#142532"));setStroke(dp(1),Color.parseColor("#263c49"));cornerRadius=dp(16).toFloat() } }
            parent.addView(box,LinearLayout.LayoutParams(-1,-2).apply { topMargin=dp(12) })
            text(box,title,16f).apply { setTextColor(Color.parseColor("#edf5f8"));setTypeface(null,Typeface.BOLD) }
            return box
        }
        fun button(parent:LinearLayout,title:String,primary:Boolean=false,action:()->Unit)=Button(this).apply {
            text=title;styleFieldButton(primary);setOnClickListener { action() };parent.addView(this)
        }
        // Allow labels to remain legible with large system text or a narrow window.
        // Rows wrap instead of hiding tabs in a horizontally scrolling strip.
        fun tabRows(tabs:List<TextView>):LinearLayout {
            val width=resources.configuration.screenWidthDp
            val scale=resources.configuration.fontScale.coerceAtLeast(1f)
            val perRow=when {
                width / scale < 260f -> 2
                width < 360 || scale > 1.15f -> 3
                else -> tabs.size
            }
            return LinearLayout(this).apply {
                orientation=LinearLayout.VERTICAL
                tabs.chunked(perRow).forEach { chunk ->
                    val row=LinearLayout(this@MainActivity).apply { orientation=LinearLayout.HORIZONTAL }
                    chunk.forEach { tab ->
                        tab.setPadding(dp(3),dp(3),dp(3),dp(3))
                        row.addView(tab,LinearLayout.LayoutParams(0,-2,1f).apply { marginEnd=dp(3); bottomMargin=dp(3) })
                    }
                    addView(row)
                }
            }
        }
        val live=page(Destination.HOME, "Home", "Your phone, connections and latest field work.")
        liveDashboard=LiveDashboard(this,::openWifi,::openGps) { destination, module -> showPage(destination);module?.let(::showModule) }
        live.addView(liveDashboard)
        inputReadiness=liveDashboard.cellularReadiness.apply { text="Checking phone inputs…" }


        val diagnose=page(Destination.ANALYZE, "Analyze", "Measure and test cellular, Wi-Fi, network and equipment.",false)
        val segmentNames=listOf("Cellular","Wi-Fi","Network","Equipment")
        segmentNames.forEachIndexed { index, name ->
            val tab=TextView(this).apply {
                text=name;textSize=11f;gravity=Gravity.CENTER;isClickable=true;isFocusable=true
                minimumHeight=dp(48);contentDescription="$name module"
                setOnClickListener { showModule(AnalyzeModule.entries[index]) }
            }
            analyzeTabs.add(tab)
        }
        diagnose.addView(tabRows(analyzeTabs))
        analyzeScroll=ScrollView(this).apply { isFillViewport=true }
        val sectionRoot=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL }
        analyzeScroll.addView(sectionRoot);diagnose.addView(analyzeScroll,LinearLayout.LayoutParams(-1,0,1f))
        fun section():LinearLayout = LinearLayout(this).apply { orientation=LinearLayout.VERTICAL;sectionRoot.addView(this);analyzeSections.add(this) }
        val cellularSection=section()
        val inputs=card(cellularSection,"Phone inputs")
        cellularChoice=CheckBox(this).apply { text="Cellular measurements";styleFieldCheckBox();isChecked=true;inputs.addView(this) }
        locationChoice=CheckBox(this).apply { text="Record phone location (GPS)";styleFieldCheckBox();isChecked=false;inputs.addView(this) }
        text(inputs,"Location is optional. Coordinates are recorded only when enabled. No SIM is needed for location-only capture.")
        button(inputs,"Permissions and refresh SIMs") { if(allowed()) refresh() else requestPermissions(permissions,1) }
        subscriptions=Spinner(this).apply { styleFieldSpinner("Choose SIM for capture") };inputs.addView(subscriptions)
        cellularCaptureReadiness=text(inputs,"Checking phone inputs…",12f)
        text(inputs,"A capture stops the live monitor and replaces the latest saved capture. Archive or export earlier evidence to keep it.",12f)
        captureButton=button(inputs,"Capture",true) { takeSnapshot(null) }
        status=text(inputs,"").apply {
            visibility=View.GONE
            addTextChangedListener(object:TextWatcher {
                override fun beforeTextChanged(s:CharSequence?,start:Int,count:Int,after:Int) {}
                override fun onTextChanged(s:CharSequence?,start:Int,before:Int,count:Int) { visibility=if(s.isNullOrBlank()) View.GONE else View.VISIBLE }
                override fun afterTextChanged(s:Editable?) {}
            })
        }
        liveCellWorkspace=LiveCellWorkspace(this, { choices.getOrNull(subscriptions.selectedItemPosition-1)?.subscriptionId },
            { externalActionsEnabled() && cellularChoice.isChecked }, { channelPlan },
            { setSavedCaptureShown(!savedCapturePanel.expanded) })
        savedCapturePanel=SavedCapturePanel(this, { showPage(Destination.PROJECTS) }, ::openTool)
        liveCellWorkspace.attachSavedCapture(savedCapturePanel)
        cellularSection.addView(liveCellWorkspace)
        cellConnectionWorkspace=CellConnectionWorkspace(this) { choices.getOrNull(subscriptions.selectedItemPosition-1)?.subscriptionId }
        cellularSection.addView(cellConnectionWorkspace)
        val wifiSection=section()
        wifiConnectionCard=WifiConnectionCard(this) { openWifi() }
        wifiSection.addView(wifiConnectionCard)
        wifiButton=wifiConnectionCard.inspectButton
        val networkSection=section()
        networkTestWorkspace=NetworkTestWorkspace(this);networkSection.addView(networkTestWorkspace)
        networkSection.addView(NetworkInventoryWorkspace(this),LinearLayout.LayoutParams(-1,-2).apply { topMargin=dp(12) })
        val equipmentSection=section()
        val connect=card(equipmentSection,"Desktop connection")
        connectButton=button(connect,"Connect to Veilbreaker",true) { armUsb() }
        usbStatus=text(connect,"Disconnected · USB cable and debugging approval required. No code needs to be typed.")
        stopUsbButton=button(connect,"Stop and disconnect") { stopUsb();cancelPending() }.apply { isEnabled=false }
        equipmentSection.addView(UsbHardwareWorkspace(this),LinearLayout.LayoutParams(-1,-2).apply { topMargin=dp(12) })

        val survey=page(Destination.SURVEY, "Survey", "Organize field captures and inspect GPS positions.",false)
        val surveyActions=LinearLayout(this).apply {
            orientation=if(resources.configuration.screenWidthDp / resources.configuration.fontScale.coerceAtLeast(1f) >= 320f) LinearLayout.HORIZONTAL else LinearLayout.VERTICAL
            survey.addView(this,LinearLayout.LayoutParams(-1,-2))
        }
        gpsButton=button(surveyActions,"GPS & map") { openGps() }
        walkButton=button(surveyActions,"Walk / drive test") {
            if (externalActionsEnabled()) startActivity(Intent(this,WalkTestActivity::class.java))
        }
        if(surveyActions.orientation==LinearLayout.HORIZONTAL) {
            gpsButton.layoutParams=LinearLayout.LayoutParams(0,-2,1f).apply { marginEnd=dp(6) }
            walkButton.layoutParams=LinearLayout.LayoutParams(0,-2,1f)
        }
        surveyWorkspace=SurveyWorkspace(this, { capture }, { complete -> takeSnapshot(null, complete) },
            { if(pending && connection==null) cancelPending() }, state?.getBundle("survey_workspace"))
        survey.addView(surveyWorkspace,LinearLayout.LayoutParams(-1,0,1f))

        val reports=page(Destination.PROJECTS, "Projects", "Saved captures, surveys and walks, with reports and exports.")
        reportOptionsOpen=state?.getBoolean("report_options_open",false) ?: false
        previewMode=state?.getString("report_preview_mode")?.takeIf { it in setOf("summary","details","raw") } ?: "summary"
        projectsWorkspace=ProjectsWorkspace(this) { work ->
            readStores {
                val message=runCatching(work).getOrElse { it.message ?: "The project could not be saved." }
                val latest=readLatestCapture()
                ({ projectsWorkspace.finish(message);captureArchive.refresh();reloadProjects();adoptRestoredCapture(latest) })
            }
        }
        projectsWorkspace.restoreState(state)
        card(reports,"Projects").addView(projectsWorkspace)
        val local=card(reports,"Latest capture")
        reportSummary=text(local,"No saved capture.")
        browseCellsButton=button(local,"Browse captured cells") {
            val opening=cellInventory.visibility!=View.VISIBLE
            cellInventory.visibility=if(opening) View.VISIBLE else View.GONE
            browseCellsButton.text=if(opening) "Hide captured cells" else "Browse captured cells"
        }
        cellInventory=CellInventoryWorkspace(this).apply { visibility=View.GONE };local.addView(cellInventory)
        pdfButton=button(local,"Export PDF…",true) { capture?.let(::exportCapturePdf) }
        reportStatus=text(local,"The last saved capture is kept on this phone.")
        captureExportStatus=text(local,"")
        captureExportRetry=button(local,"Choose capture export destination…") { captureDocumentExport.openPicker() }
        captureExportDiscard=button(local,"Discard pending capture export") { captureDocumentExport.discard() }
        cellularVisuals=CellularVisuals(this);local.addView(cellularVisuals)
        val reportOptions=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL }
        lateinit var reportOptionsButton:Button
        reportOptionsButton=button(local,if(reportOptionsOpen) "Hide report options" else "More report options") {
            reportOptionsOpen=!reportOptionsOpen
            reportOptions.visibility=if(reportOptionsOpen) View.VISIBLE else View.GONE
            reportOptionsButton.text=if(reportOptionsOpen) "Hide report options" else "More report options"
            reportOptionsButton.isSelected=reportOptionsOpen
        }
        reportOptionsButton.isSelected=reportOptionsOpen
        local.addView(reportOptions)
        reportOptions.visibility=if(reportOptionsOpen) View.VISIBLE else View.GONE
        exportButton=button(reportOptions,"Export capture JSON…") { capture?.let(::exportCaptureJson) }
        detailsButton=button(reportOptions,"Show cellular details") { previewMode=if(previewMode=="details") "summary" else "details";showCapture() }
        rawButton=button(reportOptions,"Show raw JSON") { previewMode=if(previewMode=="raw") "summary" else "raw";showCapture() }
        preview=text(reportOptions,"No saved capture.")
        val archiveCard=card(reports,"Capture archive")
        text(archiveCard,"Save a copy before taking another capture. Archived copies can be reviewed and exported later.",12f)
        captureArchive=CaptureArchiveWorkspace(this, { capture }, { channelPlan }, ::exportCaptureJson, ::exportCapturePdf)
        archiveCard.addView(captureArchive)
        val surveysCard=card(reports,"Surveys")
        projectSurveys=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL };surveysCard.addView(projectSurveys)
        button(surveysCard,"Open Survey") { showPage(Destination.SURVEY) }
        val walksCard=card(reports,"Walks")
        projectWalks=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL };walksCard.addView(projectWalks)
        projectWalkButton=button(walksCard,"Open walk test") { if (externalActionsEnabled()) startActivity(Intent(this,WalkTestActivity::class.java)) }
        captureDocumentExport=CaptureDocumentExport(this,state,{ externalActionsEnabled() },::updateCaptureExportControls)
        val tools=page(Destination.TOOLS, "Tools", "Calculators, field references, planning and optional online lookup.")
        val names=listOf("Calculate", "References", "Planning", "Online")
        val tabs=names.map { name -> TextView(this).apply { text=name;textSize=12f;gravity=Gravity.CENTER;minimumHeight=dp(48);isClickable=true;isFocusable=true;contentDescription="$name tools" } }
        tools.addView(tabRows(tabs))
        val calculatorWorkspace=LinearLayout(this).apply {
            orientation=LinearLayout.VERTICAL
            val converters=WirelessToolsWorkspace(this@MainActivity).apply { visibility=View.GONE }
            lateinit var converterToggle:Button
            converterToggle=button(this,"Show two-way Wi-Fi and power converters") {
                val show=converters.visibility==View.GONE
                converters.visibility=if(show) View.VISIBLE else View.GONE
                converterToggle.text=if(show) "Hide two-way converters" else "Show two-way Wi-Fi and power converters"
            }
            addView(converters)
            engineeringTools=EngineeringToolsWorkspace(this@MainActivity)
            addView(engineeringTools)
        }
        val planningWorkspace=PlanningModelsWorkspace(this) { capture }
        val onlineWorkspace=OnlineLookupWorkspace(this, onUseCandidate = { candidate ->
            AlertDialog.Builder(this).setTitle("Use OpenCellID candidate in FWA planning?")
                .setMessage("This replaces the candidate-site coordinates in the current FWA form. Antenna coordinates and frequency are unchanged. OpenCellID is a community-derived estimate, not a verified tower or line-of-sight result.")
                .setPositiveButton("Use candidate") { _,_ ->
                    planningWorkspace.useOpenCellCandidate(candidate)
                    showToolsTab(2)
                    tools.post { (tools.parent as? ScrollView)?.smoothScrollTo(0,0) }
                }.setNegativeButton("Cancel", null).show()
        }, captureProvider = { capture })
        val workspaces=listOf(calculatorWorkspace,WirelessReferenceWorkspace(this),planningWorkspace,onlineWorkspace)
        workspaces.forEach { tools.addView(it) }
        val aboutCard=card(tools,"About and licences")
        text(aboutCard,"${AppIdentity.PRODUCT} $installedVersion · ${AppIdentity.COPYRIGHT}",12f)
        button(aboutCard,"Show copyright and third-party notices") { showAbout() }
        showToolsTab = { selected ->
            workspaces.forEachIndexed { i, workspace -> workspace.visibility=if(i==selected) View.VISIBLE else View.GONE }
            tabs.forEachIndexed { i, tab ->
                tab.background=background(if(i==selected) "#28505b" else "#172c38")
                tab.setTextColor(Color.parseColor(if(i==selected) "#f1fbfb" else "#b6c9d1"));tab.isSelected=i==selected
                tab.contentDescription=tab.text.toString()+" tools"+if(i==selected) ", selected" else ""
            }
        }
        tabs.forEachIndexed { i, tab -> tab.setOnClickListener { showToolsTab(i) } };showToolsTab(0)
        // One row of five: labels grow with system text up to 130%; long-press shows the name.
        val bar=LinearLayout(this).apply { orientation=LinearLayout.HORIZONTAL;setPadding(dp(6),dp(6),dp(6),dp(6));setBackgroundColor(Color.parseColor("#0b1921")) }
        val labels=listOf("Home","Analyze","Survey","Tools","Projects")
        val icons=listOf(R.drawable.ic_nav_live,R.drawable.ic_nav_diagnose,R.drawable.ic_nav_survey,R.drawable.ic_nav_tools,R.drawable.ic_nav_reports)
        val labelDp=WorkspaceNavigation.navLabelDp(resources.configuration.fontScale)
        Destination.entries.forEachIndexed { index, page ->
            val item=LinearLayout(this).apply { orientation=LinearLayout.VERTICAL;gravity=Gravity.CENTER;isClickable=true;isFocusable=true;contentDescription=labels[index];tooltipText=labels[index];minimumHeight=dp(54);setOnClickListener { showPage(page) } }
            val icon=ImageView(this).apply { setImageResource(icons[index]);contentDescription=null }
            val caption=TextView(this).apply { text=labels[index];setTextSize(TypedValue.COMPLEX_UNIT_DIP,labelDp);maxLines=1;ellipsize=android.text.TextUtils.TruncateAt.END;gravity=Gravity.CENTER }
            item.addView(icon,LinearLayout.LayoutParams(dp(21),dp(21)));item.addView(caption)
            bar.addView(item,LinearLayout.LayoutParams(0,-2,1f));navItems.add(item);navLabels.add(caption);navIcons.add(icon)
        }
        shell.addView(bar)
        if(state!=null) {
            cellularChoice.isChecked=state.getBoolean("cellular_input",true)
            locationChoice.isChecked=state.getBoolean("location_input",false)
        }
        cellularChoice.setOnCheckedChangeListener { _,_->refresh() }
        locationChoice.setOnCheckedChangeListener { _,_->refresh() }
        subscriptions.onItemSelectedListener=object:android.widget.AdapterView.OnItemSelectedListener {
            override fun onItemSelected(parent:android.widget.AdapterView<*>?, view:View?, position:Int, id:Long) { cellConnectionWorkspace.selectionChanged();liveCellWorkspace.selectionChanged();updateCaptureReadiness() }
            override fun onNothingSelected(parent:android.widget.AdapterView<*>?) { cellConnectionWorkspace.selectionChanged();liveCellWorkspace.selectionChanged();updateCaptureReadiness() }
        }
        capture=readLatestCapture()
        showCapture();refresh()
        if(state?.containsKey("selected_subscription_id")==true) {
            subscriptions.setSelection(SimSelection.spinnerPosition(choices.map { it.subscriptionId },state.getInt("selected_subscription_id")))
            updateCaptureReadiness()
        }
        showModule(WorkspaceNavigation.restoreModule(state?.getString("analyze_module"),state?.takeIf { it.containsKey("diagnose_section") }?.getInt("diagnose_section")))
        showPage(WorkspaceNavigation.restoreDestination(state?.getString("destination"),state?.takeIf { it.containsKey("workspace_page") }?.getInt("workspace_page")))
        captureDocumentExport.activate()
    }
    private fun allowed() = (!cellularChoice.isChecked || (checkSelfPermission(Manifest.permission.READ_PHONE_STATE)==PackageManager.PERMISSION_GRANTED && checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)==PackageManager.PERMISSION_GRANTED)) &&
        (!locationChoice.isChecked || checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)==PackageManager.PERMISSION_GRANTED)
    private fun exportCapturePdf(value:JSONObject) {
        if (!externalActionsEnabled()) return
        try { captureDocumentExport.startPdf(value,channelPlan) }
        catch (_:Exception) { reportStatus.text="Could not prepare the field report. The saved capture is unchanged." }
    }
    private fun exportCaptureJson(value:JSONObject) {
        if (!externalActionsEnabled()) return
        captureDocumentExport.startJson(value)
    }
    private fun refresh() {
        if(connection!=null) return
        val selectedId=choices.getOrNull(subscriptions.selectedItemPosition-1)?.subscriptionId
        choices=try { if(checkSelfPermission(Manifest.permission.READ_PHONE_STATE)==PackageManager.PERMISSION_GRANTED) getSystemService(SubscriptionManager::class.java).activeSubscriptionInfoList ?: emptyList() else emptyList() } catch(_:SecurityException) { emptyList() }
        subscriptions.adapter=FieldSpinnerAdapter(this,listOf("Choose a SIM")+choices.map { "SIM ${it.simSlotIndex+1} · ${it.displayName}" })
        subscriptions.setSelection(SimSelection.spinnerPosition(choices.map { it.subscriptionId },selectedId))
        subscriptions.isEnabled=cellularChoice.isChecked
        if (::liveDashboard.isInitialized) liveDashboard.showSims(allowedPhone(), choices.map { HomeSim(it.simSlotIndex, it.displayName?.toString().orEmpty().ifBlank { "Name not exposed" }) })
        updateCaptureReadiness()
        syncExternalActions()
    }
    private fun allowedPhone()=checkSelfPermission(Manifest.permission.READ_PHONE_STATE)==PackageManager.PERMISSION_GRANTED
    private fun readinessInputs()=ReadinessInputs(desktopActive=connection!=null, capturing=pending, cellular=cellularChoice.isChecked,
        location=locationChoice.isChecked, permitted=allowed(), simChosen=choices.getOrNull(subscriptions.selectedItemPosition-1)!=null)
    private fun updateCaptureReadiness() {
        if (!::inputReadiness.isInitialized || !::subscriptions.isInitialized) return
        val readiness=readinessInputs()
        inputReadiness.text=CaptureReadiness.message(readiness,ReadinessPlace.HOME)
        if (::captureButton.isInitialized) captureButton.isEnabled=CaptureReadiness.canCapture(readiness)
        if (::cellularCaptureReadiness.isInitialized) cellularCaptureReadiness.text=CaptureReadiness.message(readiness,ReadinessPlace.ANALYZE)
    }
    override fun onRequestPermissionsResult(code:Int,p:Array<out String>,results:IntArray) { super.onRequestPermissionsResult(code,p,results);if(code==1) { refresh();liveDashboard.refreshWifi();if(::wifiConnectionCard.isInitialized) wifiConnectionCard.refresh() } }
    private fun takeSnapshot(target:UsbSession?, onComplete: ((Result<JSONObject>) -> Unit)? = null) {
        fun reject(message: String) { status.text=message; onComplete?.invoke(Result.failure(IllegalStateException(message))) }
        if(pending) { reject("A capture is already in progress."); return }
        if(target==null && connection!=null) { reject("Stop the Desktop session before capturing on the phone."); return }
        val useCell=connection?.cellular ?: cellularChoice.isChecked
        val useLocation=connection?.location ?: locationChoice.isChecked
        if(!allowed()) { target?.finish("partial");reject("Permission unavailable. Stop and grant permissions again.");return }
        val selected=choices.getOrNull(subscriptions.selectedItemPosition-1)
        if(useCell && selected==null) { target?.finish("partial");reject("Choose a SIM for cellular measurements.");return }
        if(!useCell && !useLocation) { reject("Choose at least one input.");return }
        if(target==null) try { location.start(useLocation) } catch(_:RuntimeException) { reject("Location service unavailable. Previous evidence is retained.");return }
        pendingSnapshotCompletion=onComplete
        val epoch=++generation;pending=true;lockInputs(true)
        val started=Instant.now().toString()
        val locationDeadline=SystemClock.elapsedRealtime()+30000
        var cellResponseUtc:String?=null
        status.text=if(useCell) "Collecting cellular measurements…" else "Collecting location…"
        fun finish(cells:List<CellInfo>?,error:String?) {
            if(epoch!=generation || !pending || (target!=null && target!==connection?.session)) return
            pending=false
            val elapsed=SystemClock.elapsedRealtime()
            var result:Result<JSONObject>?=null
            try {
                val stillPresent=!useCell || getSystemService(SubscriptionManager::class.java).activeSubscriptionInfoList?.any { it.subscriptionId==selected!!.subscriptionId }==true
                val source=if(stillPresent) cells.orEmpty() else emptyList()
                val locationValue=if(useLocation) location.atReceipt(elapsed) else null
                val assessment=CaptureAssessment.assess(useCell,source.size,stillPresent,error,useLocation,locationValue?.optString("status"))
                val outcome=assessment.outcome
                val notes=assessment.notes.toMutableList()
                if(useLocation && cellResponseUtc!=null) notes.add("Cell response and phone location were acquired separately; their timestamps may differ.")
                val snapshot=CaptureSerializer.envelope(Build.MANUFACTURER,Build.MODEL,Build.VERSION.RELEASE,Build.VERSION.SDK_INT,BuildConfig.VERSION_NAME,
                    source.take(256).map { CellularSnapshot.cell(it,elapsed) },elapsed,outcome,notes,started)
                val observation=snapshot.getJSONArray("observations").getJSONObject(0)
                cellResponseUtc?.let { observation.put("cell_response_received_utc",it) }
                snapshot.getJSONObject("collection").put("inputs",JSONObject().put("cellular",useCell).put("location",useLocation))
                if(locationValue!=null) observation.put("location",locationValue)
                if(useCell) {
                    val manager=getSystemService(TelephonyManager::class.java).createForSubscriptionId(selected!!.subscriptionId)
                    snapshot.getJSONArray("subscriptions").getJSONObject(0).put("network_operator",manager.networkOperatorName).put("sim_carrier",selected.carrierName?.toString() ?: "")
                } else {
                    snapshot.getJSONArray("subscriptions").getJSONObject(0).put("key","location-only").put("kind","location_only")
                    observation.put("subscription_key","location-only")
                }
                if(target!=null) { target.accept(snapshot);if(!stillPresent || !allowed()) target.finish("partial") }
                else { save(snapshot);result=Result.success(snapshot) }
                val loc=observation.optJSONObject("location")
                val prefix=if(outcome=="partial") "Partial capture saved" else "Capture saved"
                status.text=if(loc==null) "$prefix · location off" else "$prefix · " + LocationEvidence.describeCaptured(loc)
            } catch(_:Exception) { target?.finish("partial");status.text="Capture unavailable. Previous evidence is retained.";result=Result.failure(IllegalStateException("Capture unavailable. Previous evidence is retained.")) }
            if(target==null) location.stop()
            lockInputs(connection!=null);showCapture()
            if(target==null) finishSnapshotRequest(result ?: Result.failure(IllegalStateException("Capture unavailable.")))
        }
        if(!useCell) {
            val waitForFix=object:Runnable {
                override fun run() {
                    if(epoch!=generation || !pending) return
                    val now=SystemClock.elapsedRealtime()
                    val state=location.atReceipt(now).optString("status")
                    if(!CaptureWaitPolicy.waitForLocation(target==null,useLocation,state,now,locationDeadline)) finish(emptyList(),null)
                    else { status.text="Waiting for GPS fix… Keep the phone near a clear view of the sky.";handler.postDelayed(this,1000) }
                }
            }
            handler.postDelayed(waitForFix,1000);return
        }
        var cellResponseReceived=false
        lateinit var cellTimeout:Runnable
        fun cellularComplete(cells:List<CellInfo>?,error:String?) {
            if(epoch!=generation || !pending || cellResponseReceived || (target!=null && target!==connection?.session)) return
            cellResponseReceived=true;handler.removeCallbacks(cellTimeout)
            if(error==null && cells!=null) cellResponseUtc=Instant.now().toString()
            val waitForFix=object:Runnable {
                override fun run() {
                    if(epoch!=generation || !pending) return
                    val now=SystemClock.elapsedRealtime()
                    val state=if(useLocation) location.atReceipt(now).optString("status") else null
                    if(CaptureWaitPolicy.waitForLocation(target==null,useLocation,state,now,locationDeadline)) {
                        status.text="Cell response received · waiting for GPS fix (up to 30 seconds total)…"
                        handler.postDelayed(this,1000)
                    } else finish(cells,error)
                }
            }
            waitForFix.run()
        }
        cellTimeout=Runnable { cellularComplete(null,"Cell request timed out") }
        handler.postDelayed(cellTimeout,15000)
        try {
            getSystemService(TelephonyManager::class.java).createForSubscriptionId(selected!!.subscriptionId).requestCellInfoUpdate(mainExecutor,object:TelephonyManager.CellInfoCallback() {
                override fun onCellInfo(info:MutableList<CellInfo>) { cellularComplete(info,null) }
                override fun onError(code:Int,detail:Throwable?) { cellularComplete(null,"Cell information unavailable") }
            })
        } catch(_:Exception) { cellularComplete(null,"Cell information unavailable") }
    }
    private fun save(value:JSONObject) {
        val file=AtomicFile(filesDir.resolve("last-capture.json"))
        val stream=file.startWrite()
        try { stream.write(value.toString().toByteArray(Charsets.UTF_8));file.finishWrite(stream) }
        catch(error:Exception) { file.failWrite(stream);throw error }
        capture=value
    }
    private fun finishSnapshotRequest(result:Result<JSONObject>) {
        val completion=pendingSnapshotCompletion;pendingSnapshotCompletion=null;completion?.invoke(result)
    }
    private fun setSavedCaptureShown(shown:Boolean) {
        savedCapturePanel.expanded=shown
        liveCellWorkspace.setSavedCaptureShown(savedCapturePanel.expanded)
    }
    private fun readLatestCapture():JSONObject? = try { JSONObject(AtomicFile(filesDir.resolve("last-capture.json")).openRead().bufferedReader().use { it.readText() }) } catch(_:Exception) { null }
    /** A restore fills only an empty latest-capture slot, so this adopts it only while no capture is shown or being taken. */
    private fun adoptRestoredCapture(latest:JSONObject?) { if(latest!=null && capture==null && !pending) { capture=latest;showCapture() } }
    private fun showCapture() {
        val value=capture
        if (::savedCapturePanel.isInitialized) {
            savedCapturePanel.show(value,if(value==null) null else channelPlan)
            // A new capture made while Analyze › Cellular is open opens in place; loading the screen does not.
            val time=value?.optString("created_utc")
            if (value==null) setSavedCaptureShown(false)
            else if (captureShownBefore && time!=shownCaptureTime && currentPage==Destination.ANALYZE && analyzeModule==AnalyzeModule.CELLULAR) setSavedCaptureShown(true)
            shownCaptureTime=time;captureShownBefore=true
        }
        if (::browseCellsButton.isInitialized) {
            browseCellsButton.isEnabled=value!=null
            if (value==null && cellInventory.visibility==View.VISIBLE) { cellInventory.visibility=View.GONE;browseCellsButton.text="Browse captured cells" }
        }
        if (::liveCellWorkspace.isInitialized) liveCellWorkspace.setCaptureAvailable(value!=null)
        cellularVisuals.showCapture(value,if(value==null) null else channelPlan)
        cellInventory.showCapture(value,if(value==null) null else channelPlan)
        liveDashboard.showCapture(value,if(value==null) null else channelPlan)
        reportSummary.text=if(value==null) "No saved capture. Capture in Analyze › Cellular to create a report." else CaptureSummaryText.lines(value,channelPlan).joinToString("\n")
        preview.text=if(value==null || previewMode=="summary") "" else if(previewMode=="raw") {
            val rawText=value.toString(2)
            rawText.take(20000)+if(rawText.length>20000) "\n[Preview truncated; export retains the complete capture.]" else ""
        } else {
            val details=CellularOverview.render(value,channelPlan)
            details.take(40000)+if(details.length>40000) "\n[Preview truncated; export retains the complete capture.]" else ""
        }
        preview.visibility=if(value==null || previewMode=="summary") View.GONE else View.VISIBLE
        detailsButton.text=if(previewMode=="details") "Hide cellular details" else "Show cellular details"
        rawButton.text=if(previewMode=="raw") "Hide raw JSON" else "Show raw JSON"
        detailsButton.isEnabled=value!=null;rawButton.isEnabled=value!=null
        syncExternalActions()
    }
    private fun lockInputs(locked:Boolean) { cellularChoice.isEnabled=!locked;locationChoice.isEnabled=!locked;subscriptions.isEnabled=!locked && cellularChoice.isChecked;updateCaptureReadiness();syncExternalActions() }
    private fun cancelPending() { generation++;pending=false;location.stop();lockInputs(connection!=null);showCapture();finishSnapshotRequest(Result.failure(IllegalStateException("Capture cancelled; previous evidence is retained."))) }
    private fun armUsb() {
        val readiness=readinessInputs()
        if(!CaptureReadiness.canCapture(readiness)) { if(connection==null) usbStatus.text=CaptureReadiness.message(readiness,ReadinessPlace.HOME);return }
        val conn=UsbConnection({SystemClock.elapsedRealtime()},cellularChoice.isChecked,locationChoice.isChecked,{session->takeSnapshot(session)},{save(it);showCapture()},
            { generation++;pending=false;location.start(locationChoice.isChecked) },{ generation++;pending=false;location.stop() })
        connection=conn
        feedEquipment()
        stopUsbButton.isEnabled=true;connectButton.isEnabled=false
        val pairing=UsbPairing({SystemClock.elapsedRealtime()},conn.token)
        try {
            endpoint=LoopbackEndpoint { name,token,body->
                val latch=java.util.concurrent.CountDownLatch(1);var response:JSONObject?=null
                handler.post {
                    try {
                        if(connection===conn) {
                            if(name=="pair" || name=="pair_status") {
                                val pairId=body.getString("pair_id")
                                val result=JSONObject().put("protocol",1).put("request_id",body.getString("request_id")).put("session_id",conn.id).put("status","armed").put("capabilities",conn.capabilities())
                                if(name=="pair") {
                                    pairing.begin(pairId,body.getString("code"))
                                    val survey=body.optBoolean("survey_mode",false)
                                    android.app.AlertDialog.Builder(this).setTitle("Connect to Veilbreaker?")
                                        .setMessage("Match Desktop code: ${body.getString("code")}\n" + if(survey) "Allow repeated survey tests while this app stays visible? Approval expires after 15 idle minutes or 60 total minutes." else "Allow one diagnostic capture?")
                                        .setPositiveButton("Codes match — connect") { _,_->runCatching { if(connection===conn) { pairing.approve(pairId);conn.approve(survey) } } }
                                        .setNegativeButton("Reject") { _,_->pairing.deny() }.setOnCancelListener { pairing.deny() }.show()
                                } else { val credential=pairing.poll(pairId);result.put("paired",credential!=null);if(credential!=null) result.put("token",credential) }
                                response=result
                            } else response=conn.command(name,token,body)
                        }
                    } catch(_:Exception) { } finally { latch.countDown() }
                }
                require(latch.await(2,java.util.concurrent.TimeUnit.SECONDS));response ?: throw IllegalArgumentException("Connection unavailable")
            }
            lockInputs(true);usbStatus.text="Ready for Desktop · confirm the matching code here. Keep this app visible."
            window.addFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
            fun tick() { if(connection!==conn) return;conn.expire();handler.postDelayed({tick()},1000) };tick()
        } catch(_:Exception) { stopUsb();usbStatus.text="USB endpoint unavailable. Stop another companion and retry." }
    }
    private fun stopUsb() { endpoint?.close();endpoint=null;connection?.revoke();connection=null;feedEquipment();if(::stopUsbButton.isInitialized) { stopUsbButton.isEnabled=false;connectButton.isEnabled=true };location.stop();usbStatus.text="Disconnected · reconnect for another survey.";window.clearFlags(android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON) }
    // Permissions may be granted in Settings or another screen; re-read them when the user comes back.
    override fun onStart() {
        super.onStart();if(::subscriptions.isInitialized) refresh()
        // onCreate already read the page it showed; later starts (back from walk test, GPS, another app) read again.
        if(firstStart) { firstStart=false;return }
        if(currentPage==Destination.HOME) feedHome()
        if(currentPage==Destination.PROJECTS) reloadProjects()
    }
    override fun onDestroy() { storeReader.shutdownNow();super.onDestroy() }
    override fun onStop() { liveCellWorkspace.stop();networkTestWorkspace.cancel();stopUsb();cancelPending();super.onStop() }
    @Deprecated("Platform result keeps companion dependency-light")
    override fun onActivityResult(request:Int,result:Int,data:Intent?) {
        super.onActivityResult(request,result,data)
        if(surveyWorkspace.onActivityResult(request,result,data)) return
        if(projectsWorkspace.onResult(request,result,data)) return
        if(request==CaptureDocumentExport.JSON_REQUEST || request==CaptureDocumentExport.PDF_REQUEST) {
            captureDocumentExport.onResult(request,result,data); return
        }
    }
}
