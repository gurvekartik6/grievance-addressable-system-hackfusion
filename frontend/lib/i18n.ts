const catalog: Record<string,[string,string]> = {
"Live Gemini synthetic demonstration":["लाइव जेमिनी कृत्रिम प्रदर्शन","लाइव्ह जेमिनी कृत्रिम प्रात्यक्षिक"],
"Only approved synthetic dataset text is sent to Gemini. No real citizen details are sent. Results are advisory and do not change any case.":["जेमिनी को केवल स्वीकृत कृत्रिम डेटा भेजा जाता है। वास्तविक नागरिक विवरण नहीं भेजे जाते। परिणाम केवल सलाह हैं।","जेमिनीला फक्त मंजूर कृत्रिम डेटा पाठवला जातो. खरे नागरिक तपशील पाठवले जात नाहीत. निकाल केवळ सल्ला आहेत."],
"Synthetic example":["कृत्रिम उदाहरण","कृत्रिम उदाहरण"],
"Select an example":["उदाहरण चुनें","उदाहरण निवडा"],
"I agree to send the selected synthetic example to Gemini.":["मैं चुना गया कृत्रिम उदाहरण जेमिनी को भेजने की सहमति देता हूँ।","निवडलेले कृत्रिम उदाहरण जेमिनीला पाठवण्यास मी सहमत आहे."],
"Run Gemini assessment":["जेमिनी विश्लेषण चलाएँ","जेमिनी विश्लेषण चालवा"],
"Gemini assessment returned":["जेमिनी विश्लेषण प्राप्त हुआ","जेमिनी विश्लेषण मिळाले"],
"Category agreement":["श्रेणी सहमति","श्रेणी जुळणी"],
"Yes":["हाँ","होय"],
"No":["नहीं","नाही"],
"Staff invitations":["कर्मचारी निमंत्रण","कर्मचारी आमंत्रणे"],
"Generate a single-use, role-specific invitation for a trusted staff member. Share it privately; the code is displayed only once.":["विश्वसनीय कर्मचारी के लिए एक बार उपयोग होने वाला भूमिका-विशिष्ट निमंत्रण बनाएँ। कोड निजी रखें।","विश्वसनीय कर्मचाऱ्यासाठी एकदाच वापरता येणारे भूमिका-विशिष्ट आमंत्रण तयार करा. कोड खाजगी ठेवा."],
"Staff role":["कर्मचारी भूमिका","कर्मचारी भूमिका"],
"Grievance officer":["शिकायत अधिकारी","तक्रार अधिकारी"],
"Department officer":["विभागीय अधिकारी","विभागीय अधिकारी"],
"Administrator":["प्रशासक","प्रशासक"],
"Expires in hours":["समाप्ति (घंटे)","मुदत (तास)"],
"Generate invitation":["निमंत्रण बनाएँ","आमंत्रण तयार करा"],
"Generated invitation code":["बनाया गया निमंत्रण कोड","तयार केलेला आमंत्रण कोड"],
"Copy invitation":["निमंत्रण कॉपी करें","आमंत्रण कॉपी करा"],
"Hide code":["कोड छिपाएँ","कोड लपवा"],
"Generating…":["बना रहे हैं…","तयार होत आहे…"],
"Role":["भूमिका","भूमिका"],
"Expires":["समाप्ति","मुदत"],
"Code copied. Share privately.":["कोड कॉपी हुआ। निजी तौर पर साझा करें।","कोड कॉपी झाला. खाजगीरित्या शेअर करा."],
"Copy the code from the field.":["फ़ील्ड से कोड कॉपी करें।","फील्डमधून कोड कॉपी करा."],
"Code hidden.":["कोड छिपाया गया।","कोड लपवला."],
"Live operational intelligence":["लाइव संचालन विश्लेषण","लाइव्ह कार्यसंचालन विश्लेषण"],
"Refresh operations":["संचालन रीफ्रेश करें","कार्यसंचालन पुन्हा लोड करा"],
"No records.":["कोई रिकॉर्ड नहीं।","नोंदी नाहीत."],
"Insufficient sample":["अपर्याप्त नमूना","अपुरा नमुना"],
"Grievance queues":["शिकायत कतारें","तक्रार रांगा"],
"SLA performance":["समयसीमा प्रदर्शन","कालमर्यादा कामगिरी"],
"Work orders":["कार्य आदेश","कार्य आदेश"],
"Lifecycle bottlenecks":["जीवनचक्र में बाधाएँ","जीवनचक्रातील अडथळे"],
"Stage":["चरण","टप्पा"],
"Completed intervals":["पूर्ण अंतराल","पूर्ण कालखंड"],
"Mean hours":["औसत घंटे","सरासरी तास"],
"Workflow health":["कार्यप्रवाह स्थिति","कार्यप्रवाह स्थिती"],
"Outbox health":["आउटबॉक्स स्थिति","आउटबॉक्स स्थिती"],
"Audit activity":["ऑडिट गतिविधि","लेखापरीक्षण क्रियाकलाप"],
"Published governance policies":["प्रकाशित शासन नीतियाँ","प्रकाशित शासन धोरणे"],
"Policy":["नीति","धोरण"],
"Version":["संस्करण","आवृत्ती"],
"Human review":["मानवीय समीक्षा","मानवी पुनरावलोकन"],
"Effective":["प्रभावी","प्रभावी"],
"Required":["आवश्यक","आवश्यक"],
"Check policy":["नीति जाँचें","धोरण तपासा"],
"Data limitations":["डेटा सीमाएँ","डेटा मर्यादा"],
"Bars compare disclosed counts within each section. Hidden counts are not zero.":["बार प्रत्येक खंड की उपलब्ध संख्याएँ दिखाते हैं। छिपी संख्या शून्य नहीं है।","पट्ट्या प्रत्येक विभागातील उपलब्ध संख्या दर्शवतात. लपवलेली संख्या शून्य नाही."],
"minimum sample":["न्यूनतम नमूना","किमान नमुना"],
"Sign in to JanSahayak":["जनसहायक में साइन इन करें","जनसहायकमध्ये साइन इन करा"],
"Sign in to access your authorized services.":["अधिकृत सेवाओं के लिए साइन इन करें।","अधिकृत सेवांसाठी साइन इन करा."],
"Sign in with identity provider":["पहचान प्रदाता से साइन इन करें","ओळख प्रदात्याद्वारे साइन इन करा"],
"Activate invited staff account":["आमंत्रित कर्मचारी खाता सक्रिय करें","आमंत्रित कर्मचारी खाते सक्रिय करा"],
"Display name":["प्रदर्शित नाम","दर्शविलेले नाव"],
"Staff invitation code":["कर्मचारी निमंत्रण कोड","कर्मचारी आमंत्रण कोड"],
"Activate staff account":["कर्मचारी खाता सक्रिय करें","कर्मचारी खाते सक्रिय करा"],
"Grievance lifecycle":["शिकायत जीवनचक्र","तक्रार जीवनचक्र"],
"Load lifecycle and advisory intelligence":["जीवनचक्र और सलाह लोड करें","जीवनचक्र आणि सल्ला लोड करा"],
"Refresh grievances":["शिकायतें रीफ्रेश करें","तक्रारी पुन्हा लोड करा"],
"Resolution summary":["समाधान सारांश","निराकरण सारांश"],
"Propose resolution":["समाधान प्रस्तावित करें","निराकरण प्रस्तावित करा"],
"Approve resolution":["समाधान स्वीकृत करें","निराकरण मंजूर करा"],
"Request clarification":["स्पष्टीकरण माँगें","स्पष्टीकरण मागा"],
"Submit clarification":["स्पष्टीकरण भेजें","स्पष्टीकरण सादर करा"],
"Prepare for manual review":["मानवीय समीक्षा हेतु तैयार करें","मानवी पुनरावलोकनासाठी तयार करा"],
"Open human assignment review":["मानवीय आवंटन समीक्षा खोलें","मानवी वाटप पुनरावलोकन उघडा"],
"Accept and close":["स्वीकार कर बंद करें","स्वीकार करून बंद करा"],
"Dispute resolution":["समाधान पर विवाद करें","निराकरणावर आक्षेप घ्या"],
"Reopen grievance":["शिकायत दोबारा खोलें","तक्रार पुन्हा उघडा"],
"Uphold resolution":["समाधान कायम रखें","निराकरण कायम ठेवा"],
"Response or decision reason":["उत्तर या निर्णय का कारण","उत्तर किंवा निर्णयाचे कारण"],
"Completed work order (optional)":["पूर्ण कार्य आदेश (वैकल्पिक)","पूर्ण कार्य आदेश (ऐच्छिक)"],
"No evidence order":["कोई साक्ष्य आदेश नहीं","पुरावा आदेश नाही"],
"Evidence observation":["साक्ष्य अवलोकन","पुरावा निरीक्षण"],
"Load grievance details":["शिकायत विवरण लोड करें","तक्रार तपशील लोड करा"],
"Choose department":["विभाग चुनें","विभाग निवडा"],
"Prerequisite work orders":["पूर्व आवश्यक कार्य आदेश","पूर्वआवश्यक कार्य आदेश"],
"Department coordination and officer assignment":["विभाग समन्वय और अधिकारी आवंटन","विभाग समन्वय आणि अधिकारी वाटप"],
"Supporting department":["सहायक विभाग","सहाय्यक विभाग"],
"Confirm supporting department":["सहायक विभाग की पुष्टि करें","सहाय्यक विभागाची पुष्टी करा"],
"Assigned officer":["आवंटित अधिकारी","नियुक्त अधिकारी"],
"Choose eligible officer":["योग्य अधिकारी चुनें","पात्र अधिकारी निवडा"],
"Assignment reason":["आवंटन का कारण","वाटपाचे कारण"],
"Designate officer":["अधिकारी नियुक्त करें","अधिकारी नियुक्त करा"],
"Acknowledge my assignment":["मेरा आवंटन स्वीकार करें","माझे वाटप स्वीकारा"],
"Escalate overdue dependency":["लंबित निर्भरता आगे भेजें","मुदतबाह्य अवलंबित्व पुढे पाठवा"],
"Save workflow checkpoint":["कार्यप्रवाह चेकपॉइंट सहेजें","कार्यप्रवाह चेकपॉइंट जतन करा"],
"Resume advisory workflow":["सलाह कार्यप्रवाह फिर शुरू करें","सल्ला कार्यप्रवाह पुन्हा सुरू करा"],
"approve for assignment":["आवंटन हेतु स्वीकृत करें","वाटपासाठी मंजूर करा"],
"reject":["अस्वीकार करें","नाकारा"],
"Failed event recovery":["विफल घटना पुनर्प्राप्ति","अयशस्वी घटना पुनर्प्राप्ती"],
"Load failed events":["विफल घटनाएँ लोड करें","अयशस्वी घटना लोड करा"],
"No failed events.":["कोई विफल घटना नहीं।","अयशस्वी घटना नाहीत."],
"Home":["होम","मुख्यपृष्ठ"],
"No pending reviews. Open the case queue to prepare a grievance.":["कोई लंबित समीक्षा नहीं। शिकायत तैयार करने के लिए कतार खोलें।","प्रलंबित पुनरावलोकन नाही. तक्रार तयार करण्यासाठी रांग उघडा."],
"No work orders yet. Select an approved grievance to begin.":["अभी कोई कार्य आदेश नहीं। स्वीकृत शिकायत चुनें।","अद्याप कार्य आदेश नाहीत. मंजूर तक्रार निवडा."],
"No case intelligence available.":["शिकायत विश्लेषण उपलब्ध नहीं।","तक्रार विश्लेषण उपलब्ध नाही."],
"Historical retrieval and execution details are suppressed for protected cases.":["संरक्षित मामलों में ऐतिहासिक खोज और कार्यप्रवाह विवरण छिपे हैं।","संरक्षित प्रकरणांत ऐतिहासिक शोध आणि कार्यप्रवाह तपशील लपवले आहेत."],
"No recorded steps.":["कोई दर्ज चरण नहीं।","नोंदवलेले टप्पे नाहीत."],
"Policy and advisory decision":["नीति और सलाहकारी निर्णय","धोरण आणि सल्लागार निर्णय"],
"Recorded outcome":["दर्ज परिणाम","नोंदवलेला निकाल"],
"Recorded assessment predates the current case version.":["दर्ज विश्लेषण वर्तमान संस्करण से पुराना है।","नोंदवलेले विश्लेषण सध्याच्या आवृत्तीपेक्षा जुने आहे."],
"Missing fields":["अनुपलब्ध फ़ील्ड","गहाळ फील्ड"],
"Synthetic historical references are not proof of current conditions.":["कृत्रिम ऐतिहासिक संदर्भ वर्तमान स्थिति का प्रमाण नहीं हैं।","कृत्रिम ऐतिहासिक संदर्भ सध्याच्या स्थितीचा पुरावा नाहीत."],
"Evidence hash":["साक्ष्य हैश","पुरावा हॅश"],
"No historical evidence returned.":["ऐतिहासिक साक्ष्य नहीं मिला।","ऐतिहासिक पुरावा मिळाला नाही."],
"Candidates are suggestions, not confirmed duplicates.":["संभावित मामले केवल सुझाव हैं, पुष्टि नहीं।","संभाव्य प्रकरणे केवळ सूचना आहेत, पुष्टी नाही."],
"submitted":["प्रस्तुत","सादर"],
"enrichment pending":["विश्लेषण लंबित","विश्लेषण प्रलंबित"],
"enrichment delayed":["विश्लेषण में देरी","विश्लेषण विलंबित"],
"triage":["प्रारंभिक समीक्षा","प्राथमिक छाननी"],
"awaiting clarification":["स्पष्टीकरण लंबित","स्पष्टीकरण प्रलंबित"],
"human review":["मानवीय समीक्षा","मानवी पुनरावलोकन"],
"assignment pending":["आवंटन लंबित","वाटप प्रलंबित"],
"assigned":["आवंटित","वाटप झाले"],
"in progress":["कार्य जारी","काम सुरू"],
"awaiting dependency":["निर्भरता लंबित","अवलंबित्व प्रलंबित"],
"resolution proposed":["समाधान प्रस्तावित","निराकरण प्रस्तावित"],
"resolved":["समाधान हुआ","निराकरण झाले"],
"disputed":["विवादित","आक्षेप घेतलेला"],
"reopened":["पुनः खोला","पुन्हा उघडले"],
"closed":["बंद","बंद"],
"completed":["पूर्ण","पूर्ण"],
"created":["बनाया गया","तयार केले"],
"running":["चल रहा है","चालू"],
"failed":["विफल","अयशस्वी"],
"pending":["लंबित","प्रलंबित"],
"within sla":["समयसीमा के भीतर","कालमर्यादेत"],
"due soon":["समयसीमा निकट","मुदत जवळ"],
"overdue":["समयसीमा पार","मुदत संपली"],
"human review required":["मानवीय समीक्षा आवश्यक","मानवी पुनरावलोकन आवश्यक"],
"clarification required":["स्पष्टीकरण आवश्यक","स्पष्टीकरण आवश्यक"],
"manual review required":["मानवीय समीक्षा आवश्यक","मानवी पुनरावलोकन आवश्यक"],
"advisory":["सलाह","सल्ला"],
"Intelligence":["बुद्धिमत्ता","बुद्धिमत्ता"],
"Agentic AI workspace":["एजेंटिक एआई कार्यक्षेत्र","एजंटिक एआय कार्यक्षेत्र"],
"Agentic AI intelligence":["एजेंटिक एआई विश्लेषण","एजंटिक एआय विश्लेषण"],
"Recorded workflow execution":["दर्ज कार्यप्रवाह","नोंदवलेला कार्यप्रवाह"],
"Historical evidence":["ऐतिहासिक साक्ष्य","ऐतिहासिक पुरावे"],
"Potential duplicates":["संभावित डुप्लिकेट","संभाव्य पुनरावृत्ती"],
"SLA risk":["समयसीमा जोखिम","कालमर्यादा धोका"],
"Policy version":["नीति संस्करण","धोरण आवृत्ती"],
"Case summary":["शिकायत सारांश","तक्रार सारांश"],
"Open case lifecycle":["शिकायत जीवनचक्र खोलें","तक्रार जीवनचक्र उघडा"],
"Choose grievance":["शिकायत चुनें","तक्रार निवडा"],
"Select a grievance":["शिकायत चुनें","तक्रार निवडा"],
"Advisory only. Human authorization is required for execution.":["केवल सलाह। कार्यवाही के लिए मानव अनुमति आवश्यक है।","केवळ सल्ला. कार्यवाहीसाठी मानवी परवानगी आवश्यक आहे."],
"No recorded execution yet.":["अभी कोई कार्यप्रवाह दर्ज नहीं है।","अद्याप कार्यप्रवाह नोंदवलेला नाही."],
"Source reference":["स्रोत संदर्भ","स्रोत संदर्भ"],
"Lexical score":["शब्द मिलान स्कोर","शब्द जुळणी गुण"],
"Attempts":["प्रयास","प्रयत्न"],
"Queue":["कतार","रांग"],
"Invitations":["निमंत्रण","आमंत्रणे"],
"Grievance case queue":["शिकायत कतार","तक्रार रांग"],
"Department case queue":["विभागीय शिकायत कतार","विभागीय तक्रार रांग"],
"Refresh cases":["शिकायतें रीफ्रेश करें","तक्रारी पुन्हा लोड करा"],
"Loaded cases":["लोड की गई शिकायतें","लोड केलेल्या तक्रारी"],
"Search cases":["शिकायतें खोजें","तक्रारी शोधा"],
"Filter status":["स्थिति चुनें","स्थिती निवडा"],
"All statuses":["सभी स्थितियाँ","सर्व स्थिती"],
"Tracking reference":["ट्रैकिंग संदर्भ","ट्रॅकिंग संदर्भ"],
"Department":["विभाग","विभाग"],
"Status":["स्थिति","स्थिती"],
"Action":["कार्य","कृती"],
"Open case":["शिकायत खोलें","तक्रार उघडा"],
"Selected case":["चुनी हुई शिकायत","निवडलेली तक्रार"],
"Start work":["कार्य शुरू करें","काम सुरू करा"],
"Complete work":["कार्य पूरा करें","काम पूर्ण करा"],
"Open coordination":["समन्वय खोलें","समन्वय उघडा"],
"Open resolution":["समाधान खोलें","निराकरण उघडा"],
"Open pending review":["लंबित समीक्षा खोलें","प्रलंबित पुनरावलोकन उघडा"],
"No matching cases.":["कोई मिलती शिकायत नहीं।","जुळणारी तक्रार नाही."],
"No cases available. Refresh when a grievance reaches your queue.":["कोई शिकायत उपलब्ध नहीं। नई शिकायत आने पर रीफ्रेश करें।","तक्रार उपलब्ध नाही. नवीन तक्रार आल्यावर पुन्हा लोड करा."],
"Select a case to open its authorized actions. Refresh to see new assignments.":["अनुमत कार्यों के लिए शिकायत चुनें। नए आवंटन देखने के लिए रीफ्रेश करें।","अधिकृत कृतींसाठी तक्रार निवडा. नवीन वाटप पाहण्यासाठी पुन्हा लोड करा."],
"Complete all work orders before proposing a resolution.":["समाधान प्रस्तावित करने से पहले सभी कार्य आदेश पूरे करें।","निराकरण प्रस्तावापूर्वी सर्व कामे पूर्ण करा."],
"Operations":["संचालन","कार्यसंचालन"],
"Speak your complaint":["अपनी शिकायत बोलें","तुमची तक्रार बोला"],
"Stop recording":["रिकॉर्डिंग रोकें","ध्वनिमुद्रण थांबवा"],
"Review the transcript before saving.":["सहेजने से पहले लिप्यंतरण जाँचें।","जतन करण्यापूर्वी मजकूर तपासा."],
"Voice recognition unavailable. Type your complaint instead.":["आवाज़ पहचान उपलब्ध नहीं है। अपनी शिकायत टाइप करें।","आवाज ओळख उपलब्ध नाही. तक्रार टाइप करा."],
"Voice recognition is unavailable in this browser. Text entry is available.":["इस ब्राउज़र में आवाज़ पहचान उपलब्ध नहीं है। लिखित शिकायत उपलब्ध है।","या ब्राउझरमध्ये आवाज ओळख उपलब्ध नाही. मजकूर लिहू शकता."],
"Optional voice entry. Review and edit the transcript before confirmation.":["वैकल्पिक आवाज़ इनपुट। पुष्टि से पहले लिखित रूप की समीक्षा करें।","ऐच्छिक आवाज इनपुट. पुष्टीपूर्वी मजकूर तपासा व संपादित करा."],
"Voice recognition may send audio to your browser speech service. Use fictional demonstration information only. Continue?":["आवाज़ पहचान ब्राउज़र की सेवा को ऑडियो भेज सकती है। केवल काल्पनिक डेमो जानकारी का उपयोग करें। जारी रखें?","आवाज ओळख ब्राउझरच्या सेवेकडे ऑडिओ पाठवू शकते. फक्त काल्पनिक डेमो माहिती वापरा. पुढे जायचे?"],
"Describe issue":["समस्या बताएँ","समस्या सांगा"],
"Review details":["विवरण जाँचें","तपशील तपासा"],
"Registration complete":["पंजीकरण पूर्ण","नोंदणी पूर्ण"],
"Grievance registered":["शिकायत दर्ज हुई","तक्रार नोंदवली"],
"Track your complaint":["अपनी शिकायत की स्थिति देखें","तुमच्या तक्रारीची स्थिती पहा"],
"Workspace overview":["कार्यक्षेत्र अवलोकन","कार्यक्षेत्र आढावा"],

'Overview':['अवलोकन','आढावा'],'Register':['पंजीकरण','नोंदणी'],'Tracking':['स्थिति देखें','स्थिती पहा'],'Profile':['प्रोफ़ाइल','प्रोफाइल'],
'Reviews':['समीक्षा','पुनरावलोकन'],'Lifecycle':['शिकायत जीवनचक्र','तक्रार जीवनचक्र'],'Execution':['कार्यवाही','कार्यवाही'],'Coordination':['समन्वय','समन्वय'],'Analytics':['विश्लेषण','विश्लेषण'],'Simulation':['अनुकरण','अनुकरण'],'Recovery':['पुनर्प्राप्ति','पुनर्प्राप्ती'],'Workspace menu':['कार्यक्षेत्र मेनू','कार्यक्षेत्र मेनू'],'Action completed successfully.':['कार्य सफलतापूर्वक पूरा हुआ।','कार्य यशस्वीरीत्या पूर्ण झाले.'],

'Public grievance services':['सार्वजनिक शिकायत सेवाएँ','सार्वजनिक तक्रार सेवा'], 'Language':['भाषा','भाषा'], 'Development access':['विकास प्रवेश','विकास प्रवेश'], 'Use a valid access token. Session ends on navigation or refresh.':['मान्य प्रवेश टोकन का उपयोग करें। पृष्ठ बदलने या रीफ्रेश करने पर सत्र समाप्त होगा।','वैध प्रवेश टोकन वापरा. पृष्ठ बदलल्यावर किंवा रीफ्रेश केल्यावर सत्र संपेल.'], 'Access token':['प्रवेश टोकन','प्रवेश टोकन'], 'Connect':['जोड़ें','जोडा'], 'Access denied or service unavailable':['प्रवेश अस्वीकृत या सेवा अनुपलब्ध','प्रवेश नाकारला किंवा सेवा अनुपलब्ध'], 'Sign out':['साइन आउट','साइन आउट'], 'Choose a workspace':['कार्यक्षेत्र चुनें','कार्यक्षेत्र निवडा'], 'Notifications':['सूचनाएँ','सूचना'], 'Refresh notifications':['सूचनाएँ फिर से लोड करें','सूचना पुन्हा लोड करा'], 'Load timeline':['समयरेखा देखें','कालक्रम पहा'], 'Refresh work orders':['कार्य आदेश फिर से लोड करें','कार्य आदेश पुन्हा लोड करा'], 'Blocked by dependencies':['पूर्व कार्य लंबित','पूर्व कामे प्रलंबित'], 'No open dependencies':['कोई पूर्व कार्य लंबित नहीं','पूर्व कामे प्रलंबित नाहीत'], 'Select order':['कार्य चुनें','काम निवडा'], 'Filter graph':['ग्राफ फ़िल्टर करें','आलेख गाळणी'], 'Load categories':['श्रेणियाँ लोड करें','श्रेणी लोड करा'], 'New draft':['नया मसौदा','नवीन मसुदा'], 'Human review queue':['मानवीय समीक्षा कतार','मानवी पुनरावलोकन रांग'], 'Refresh queue':['कतार रीफ्रेश करें','रांग पुन्हा लोड करा'], 'Load advisory intelligence':['सलाह देखें','सल्ला पहा'], 'Reason code':['कारण कोड','कारण कोड'], 'Decision reason':['निर्णय का कारण','निर्णयाचे कारण'], 'Department execution':['विभागीय कार्यवाही','विभागीय कार्यवाही'], 'Grievance UUID':['शिकायत पहचान','तक्रार ओळख'], 'Grievance version':['शिकायत संस्करण','तक्रार आवृत्ती'], 'Get recommendation':['सुझाव प्राप्त करें','शिफारस मिळवा'], 'Confirm assignment':['आवंटन की पुष्टि','काम वाटपाची पुष्टी'], 'Confirmed department UUID':['पुष्ट विभाग पहचान','पुष्टी केलेला विभाग'], 'Work order title':['कार्य शीर्षक','कामाचे शीर्षक'], 'Instructions':['निर्देश','सूचना'], 'Prerequisite order UUIDs (comma separated)':['पूर्व कार्य पहचान (अल्पविराम से अलग)','पूर्व कामांची ओळख (स्वल्पविरामाने वेगळी)'], 'Create work order':['कार्य आदेश बनाएँ','कार्य आदेश तयार करा'], 'Work order UUID':['कार्य आदेश पहचान','कार्य आदेश ओळख'], 'Order version':['कार्य संस्करण','कामाची आवृत्ती'], 'Synthetic historical analytics':['कृत्रिम ऐतिहासिक विश्लेषण','कृत्रिम ऐतिहासिक विश्लेषण'], 'Load aggregate report':['समेकित रिपोर्ट देखें','एकत्रित अहवाल पहा'], 'Hotspots':['अधिक शिकायत वाले क्षेत्र','अधिक तक्रारींचे क्षेत्र'], 'Historical unresolved workload':['ऐतिहासिक लंबित कार्य','ऐतिहासिक प्रलंबित कामे'], 'Aggregate knowledge graph':['समेकित ज्ञान ग्राफ','एकत्रित ज्ञान आलेख'], 'Advisory recommendations':['सलाह और सुझाव','सल्ला आणि शिफारसी'], 'What-if simulation — no live changes':['परिदृश्य अनुकरण — कोई वास्तविक बदलाव नहीं','परिस्थिती अनुकरण — प्रत्यक्ष बदल नाही'], 'Run scenario':['अनुकरण चलाएँ','अनुकरण करा'], 'Loading…':['लोड हो रहा है…','लोड होत आहे…'], 'Server response received.':['सर्वर उत्तर प्राप्त हुआ।','सर्व्हरचा प्रतिसाद मिळाला.'], 'Request failed.':['अनुरोध विफल।','विनंती अयशस्वी.'], 'Submit this human decision?':['यह निर्णय भेजें?','हा निर्णय पाठवायचा?'], 'Execute approved assignment?':['स्वीकृत आवंटन लागू करें?','मंजूर वाटप लागू करायचे?'], 'Update work order? Server checks dependencies.':['कार्य अद्यतन करें? सर्वर पूर्व कार्य जाँचता है।','काम अद्ययावत करायचे? सर्व्हर पूर्व कामे तपासतो.']
};
Object.assign(catalog,{
  "Features": [
    "विशेषताएँ",
    "वैशिष्ट्ये"
  ],
  "How it works": [
    "यह कैसे काम करता है",
    "हे कसे कार्य करते"
  ],
  "About": [
    "परिचय",
    "परिचय"
  ],
  "FAQ": [
    "सामान्य प्रश्न",
    "सामान्य प्रश्न"
  ],
  "Contact": [
    "संपर्क",
    "संपर्क"
  ],
  "Describe the issue": [
    "समस्या का वर्णन करें",
    "समस्येचे वर्णन करा"
  ],
  "Choose a service category and provide a locality and clear description.": [
    "सेवा श्रेणी चुनें और स्थान तथा स्पष्ट विवरण दें।",
    "सेवा श्रेणी निवडा आणि ठिकाण व स्पष्ट वर्णन द्या."
  ],
  "Review and submit": [
    "समीक्षा करें और भेजें",
    "तपासा आणि सादर करा"
  ],
  "Check your draft and explicitly confirm the complaint.": [
    "मसौदा जाँचें और शिकायत की पुष्टि करें।",
    "मसुदा तपासा आणि तक्रारीची पुष्टी करा."
  ],
  "Track progress": [
    "प्रगति देखें",
    "प्रगती पहा"
  ],
  "Keep your registration reference and view updates in your account.": [
    "पंजीकरण संदर्भ रखें और खाते में अपडेट देखें।",
    "नोंदणी संदर्भ जतन करा आणि खात्यातील अद्यतने पहा."
  ],
  "Review the outcome": [
    "परिणाम की समीक्षा करें",
    "निकाल तपासा"
  ],
  "Accept a resolution or raise a dispute if the problem remains.": [
    "समाधान स्वीकार करें या समस्या बनी रहे तो विवाद दर्ज करें।",
    "निराकरण स्वीकारा किंवा समस्या कायम असल्यास आक्षेप नोंदवा."
  ],
  "Guided registration": [
    "मार्गदर्शित पंजीकरण",
    "मार्गदर्शित नोंदणी"
  ],
  "Save a draft and verify your details before submitting.": [
    "भेजने से पहले मसौदा सहेजें और विवरण जाँचें।",
    "सादर करण्यापूर्वी मसुदा जतन करा आणि तपशील तपासा."
  ],
  "Transparent tracking": [
    "पारदर्शी ट्रैकिंग",
    "पारदर्शक मागोवा"
  ],
  "Follow your own grievance history and resolution status.": [
    "अपनी शिकायत का इतिहास और समाधान स्थिति देखें।",
    "स्वतःच्या तक्रारीचा इतिहास आणि निराकरण स्थिती पहा."
  ],
  "Human oversight": [
    "मानवीय निगरानी",
    "मानवी देखरेख"
  ],
  "AI suggestions assist authorized reviewers; people remain responsible for decisions.": [
    "एआई सुझाव अधिकृत समीक्षकों की सहायता करते हैं; निर्णयों की जिम्मेदारी मनुष्यों की है।",
    "एआय सूचना अधिकृत पुनरावलोकनकर्त्यांना मदत करतात; निर्णयांची जबाबदारी माणसांची आहे."
  ],
  "Department coordination": [
    "विभाग समन्वय",
    "विभाग समन्वय"
  ],
  "Authorized teams coordinate work orders and dependencies.": [
    "अधिकृत दल कार्य आदेश और निर्भरताओं का समन्वय करते हैं।",
    "अधिकृत पथके कार्य आदेश आणि अवलंबित्वांचा समन्वय करतात."
  ],
  "Multilingual workspace": [
    "बहुभाषी कार्यक्षेत्र",
    "बहुभाषिक कार्यक्षेत्र"
  ],
  "English, Hindi and Marathi are supported in the existing workspace.": [
    "कार्यक्षेत्र में अंग्रेज़ी, हिंदी और मराठी उपलब्ध हैं।",
    "कार्यक्षेत्रात इंग्रजी, हिंदी आणि मराठी उपलब्ध आहेत."
  ],
  "Civic intelligence": [
    "नागरिक सेवा विश्लेषण",
    "नागरी सेवा विश्लेषण"
  ],
  "Synthetic historical analysis supports investigation, not automatic spending or enforcement.": [
    "कृत्रिम ऐतिहासिक विश्लेषण जाँच में सहायता करता है, स्वचालित खर्च या प्रवर्तन में नहीं।",
    "कृत्रिम ऐतिहासिक विश्लेषण तपासाला मदत करते, स्वयंचलित खर्च किंवा अंमलबजावणीला नाही."
  ],
  "Is this an official government service?": [
    "क्या यह आधिकारिक सरकारी सेवा है?",
    "ही अधिकृत सरकारी सेवा आहे का?"
  ],
  "No. JanSahayak AI is a hackathon prototype. Use the official CPGRAMS portal for actual government grievances.": [
    "नहीं। जनसहायक एआई एक हैकाथॉन प्रोटोटाइप है। वास्तविक सरकारी शिकायतों के लिए आधिकारिक CPGRAMS पोर्टल का उपयोग करें।",
    "नाही. जनसहायक एआय हा हॅकाथॉन प्रोटोटाइप आहे. वास्तविक सरकारी तक्रारींसाठी अधिकृत CPGRAMS पोर्टल वापरा."
  ],
  "How do I register a complaint?": [
    "शिकायत कैसे दर्ज करें?",
    "तक्रार कशी नोंदवावी?"
  ],
  "Sign in, open your citizen workspace, save your profile, describe the issue, save a draft and confirm it.": [
    "साइन इन करें, नागरिक कार्यक्षेत्र खोलें, प्रोफ़ाइल सहेजें, समस्या बताएँ, मसौदा सहेजें और पुष्टि करें।",
    "साइन इन करा, नागरिक कार्यक्षेत्र उघडा, प्रोफाइल जतन करा, समस्या सांगा, मसुदा जतन करा आणि पुष्टी करा."
  ],
  "How do I track a complaint?": [
    "शिकायत की स्थिति कैसे देखें?",
    "तक्रारीची स्थिती कशी पाहावी?"
  ],
  "Sign in to the same account and open My grievances. You can also search using your tracking reference.": [
    "उसी खाते में साइन इन करें और मेरी शिकायतें खोलें। ट्रैकिंग संदर्भ से भी खोज सकते हैं।",
    "त्याच खात्यात साइन इन करून माझ्या तक्रारी उघडा. ट्रॅकिंग संदर्भानेही शोध घेता येतो."
  ],
  "Can I change a draft?": [
    "क्या मैं मसौदा बदल सकता हूँ?",
    "मी मसुदा बदलू शकतो का?"
  ],
  "Yes, before confirmation. Check the updated details before submitting.": [
    "हाँ, पुष्टि से पहले। भेजने से पहले नए विवरण जाँचें।",
    "होय, पुष्टीपूर्वी. सादर करण्यापूर्वी अद्ययावत तपशील तपासा."
  ],
  "What if the resolution is unsatisfactory?": [
    "समाधान संतोषजनक न हो तो क्या करें?",
    "निराकरण समाधानकारक नसल्यास काय करावे?"
  ],
  "Open the resolution and submit a dispute with a reason. An authorized reviewer must assess it.": [
    "समाधान खोलें और कारण सहित विवाद दर्ज करें। अधिकृत समीक्षक इसकी जाँच करेगा।",
    "निराकरण उघडा आणि कारणासह आक्षेप नोंदवा. अधिकृत पुनरावलोकनकर्ता त्याचे मूल्यांकन करेल."
  ],
  "Why can I only see the citizen workspace?": [
    "मुझे केवल नागरिक कार्यक्षेत्र क्यों दिखता है?",
    "मला फक्त नागरिक कार्यक्षेत्र का दिसते?"
  ],
  "New accounts receive citizen access. Staff workspaces require permission assigned by an authorized administrator.": [
    "नए खातों को नागरिक प्रवेश मिलता है। कर्मचारी कार्यक्षेत्र के लिए अधिकृत प्रशासक की अनुमति आवश्यक है।",
    "नवीन खात्यांना नागरिक प्रवेश मिळतो. कर्मचारी कार्यक्षेत्रासाठी अधिकृत प्रशासकाची परवानगी आवश्यक आहे."
  ],
  "Does AI make final decisions?": [
    "क्या एआई अंतिम निर्णय लेता है?",
    "एआय अंतिम निर्णय घेते का?"
  ],
  "No. AI recommendations are advisory and protected decisions require human authorization.": [
    "नहीं। एआई सुझाव सलाहकारी हैं और संरक्षित निर्णयों के लिए मानवीय अनुमति चाहिए।",
    "नाही. एआय शिफारसी सल्लागार आहेत आणि संरक्षित निर्णयांसाठी मानवी अधिकृतता आवश्यक आहे."
  ],
  "Should I enter real personal information?": [
    "क्या मुझे वास्तविक व्यक्तिगत जानकारी देनी चाहिए?",
    "मी खरी वैयक्तिक माहिती द्यावी का?"
  ],
  "No. Use fictional demonstration data. Never enter passwords, identity numbers or confidential information.": [
    "नहीं। काल्पनिक प्रदर्शन डेटा उपयोग करें। पासवर्ड, पहचान संख्या या गोपनीय जानकारी कभी न भरें।",
    "नाही. काल्पनिक प्रात्यक्षिक डेटा वापरा. पासवर्ड, ओळख क्रमांक किंवा गोपनीय माहिती कधीही भरू नका."
  ],
  "Skip to content": [
    "मुख्य सामग्री पर जाएँ",
    "मुख्य मजकुराकडे जा"
  ],
  "HackFusion project · Demonstration service · Not an official government portal": [
    "HackFusion परियोजना · प्रदर्शन सेवा · आधिकारिक सरकारी पोर्टल नहीं",
    "HackFusion प्रकल्प · प्रात्यक्षिक सेवा · अधिकृत सरकारी पोर्टल नाही"
  ],
  "Citizen-first grievance management": [
    "नागरिक-केंद्रित शिकायत प्रबंधन",
    "नागरिक-केंद्रित तक्रार व्यवस्थापन"
  ],
  "Main navigation": [
    "मुख्य नेविगेशन",
    "मुख्य नेव्हिगेशन"
  ],
  "My workspace": [
    "मेरा कार्यक्षेत्र",
    "माझे कार्यक्षेत्र"
  ],
  "Sign in": [
    "साइन इन",
    "साइन इन"
  ],
  "Register": [
    "पंजीकरण करें",
    "नोंदणी करा"
  ],
  "Choose sign-in portal": [
    "साइन-इन पोर्टल चुनें",
    "साइन-इन पोर्टल निवडा"
  ],
  "Choose your portal": [
    "अपना पोर्टल चुनें",
    "तुमचे पोर्टल निवडा"
  ],
  "Citizen": [
    "नागरिक",
    "नागरिक"
  ],
  "Register and track grievances": [
    "शिकायतें दर्ज करें और स्थिति देखें",
    "तक्रारी नोंदवा आणि स्थिती पहा"
  ],
  "Grievance officer": [
    "शिकायत अधिकारी",
    "तक्रार अधिकारी"
  ],
  "Review evidence and AI recommendations": [
    "साक्ष्य और एआई सुझावों की समीक्षा",
    "पुरावे आणि एआय शिफारसी तपासा"
  ],
  "Department": [
    "विभाग",
    "विभाग"
  ],
  "Manage assignments and work orders": [
    "आवंटन और कार्य आदेश प्रबंधित करें",
    "कामाचे वाटप आणि कार्य आदेश व्यवस्थापित करा"
  ],
  "Administrator": [
    "प्रशासक",
    "प्रशासक"
  ],
  "District intelligence and recovery": [
    "जिला विश्लेषण और पुनर्प्राप्ति",
    "जिल्हा विश्लेषण आणि पुनर्प्राप्ती"
  ],
  "Register as": [
    "के रूप में पंजीकरण",
    "म्हणून नोंदणी"
  ],
  "Sign in as": [
    "के रूप में साइन इन",
    "म्हणून साइन इन"
  ],
  "Cancel": [
    "रद्द करें",
    "रद्द करा"
  ],
  "Sign-in unavailable. Try again later.": [
    "साइन इन उपलब्ध नहीं है। बाद में प्रयास करें।",
    "साइन इन उपलब्ध नाही. नंतर पुन्हा प्रयत्न करा."
  ],
  "Citizen registration is open. Staff registration creates an identity but privileged access requires approval.": [
    "नागरिक पंजीकरण खुला है। कर्मचारी पंजीकरण पहचान बनाता है, लेकिन विशेष प्रवेश के लिए अनुमोदन चाहिए।",
    "नागरिक नोंदणी खुली आहे. कर्मचारी नोंदणीने ओळख तयार होते, परंतु विशेष प्रवेशासाठी मंजुरी आवश्यक आहे."
  ],
  "Accessible · Accountable · Human-led": [
    "सुलभ · जवाबदेह · मानव-नेतृत्व",
    "सुलभ · उत्तरदायी · मानवी नेतृत्व"
  ],
  "Your concerns deserve a clear path to resolution.": [
    "आपकी समस्याओं के समाधान का स्पष्ट मार्ग होना चाहिए।",
    "तुमच्या समस्यांच्या निराकरणासाठी स्पष्ट मार्ग असावा."
  ],
  "Register a civic issue, follow its progress and review the outcome through one transparent platform.": [
    "एक पारदर्शी मंच पर नागरिक समस्या दर्ज करें, प्रगति देखें और परिणाम की समीक्षा करें।",
    "एका पारदर्शक मंचावर नागरी समस्या नोंदवा, प्रगती पहा आणि निकाल तपासा."
  ],
  "Register a grievance": [
    "शिकायत दर्ज करें",
    "तक्रार नोंदवा"
  ],
  "Track a grievance": [
    "शिकायत की स्थिति देखें",
    "तक्रारीची स्थिती पहा"
  ],
  "Your service journey": [
    "आपकी सेवा यात्रा",
    "तुमचा सेवा प्रवास"
  ],
  "Common civic concerns": [
    "सामान्य नागरिक समस्याएँ",
    "सामान्य नागरी समस्या"
  ],
  "Roads and public infrastructure": [
    "सड़कें और सार्वजनिक बुनियादी ढाँचा",
    "रस्ते आणि सार्वजनिक पायाभूत सुविधा"
  ],
  "Water supply": [
    "जल आपूर्ति",
    "पाणीपुरवठा"
  ],
  "Sanitation and waste": [
    "स्वच्छता और कचरा",
    "स्वच्छता आणि कचरा"
  ],
  "Street lighting": [
    "सड़क प्रकाश",
    "रस्त्यावरील दिवे"
  ],
  "Public service delivery": [
    "सार्वजनिक सेवा वितरण",
    "सार्वजनिक सेवा वितरण"
  ],
  "Other civic issues": [
    "अन्य नागरिक समस्याएँ",
    "इतर नागरी समस्या"
  ],
  "Report an issue →": [
    "समस्या दर्ज करें →",
    "समस्या नोंदवा →"
  ],
  "Built for a transparent process": [
    "पारदर्शी प्रक्रिया के लिए निर्मित",
    "पारदर्शक प्रक्रियेसाठी निर्मित"
  ],
  "Explore all features →": [
    "सभी विशेषताएँ देखें →",
    "सर्व वैशिष्ट्ये पहा →"
  ],
  "Platform features": [
    "मंच की विशेषताएँ",
    "मंचाची वैशिष्ट्ये"
  ],
  "Tools for citizens, reviewers and operational teams.": [
    "नागरिकों, समीक्षकों और संचालन दलों के लिए उपकरण।",
    "नागरिक, पुनरावलोकनकर्ते आणि कार्यसंचालन पथकांसाठी साधने."
  ],
  "Open workspace": [
    "कार्यक्षेत्र खोलें",
    "कार्यक्षेत्र उघडा"
  ],
  "What happens behind the scenes?": [
    "प्रक्रिया के भीतर क्या होता है?",
    "प्रक्रियेमध्ये काय होते?"
  ],
  "Authorized reviewers examine the complaint and applicable policy. Approved assignments proceed to department work, resolution review and citizen confirmation. A dispute may lead to independent review and reopening.": [
    "अधिकृत समीक्षक शिकायत और लागू नीति की जाँच करते हैं। अनुमोदित कार्य विभागीय कार्यवाही, समाधान समीक्षा और नागरिक पुष्टि तक जाते हैं। विवाद होने पर स्वतंत्र समीक्षा और पुनः खोलना संभव है।",
    "अधिकृत पुनरावलोकनकर्ते तक्रार आणि लागू धोरण तपासतात. मंजूर कामे विभागीय कार्यवाही, निराकरण समीक्षा आणि नागरिक पुष्टीपर्यंत जातात. आक्षेपानंतर स्वतंत्र पुनरावलोकन व पुन्हा उघडणे शक्य आहे."
  ],
  "Get started": [
    "शुरू करें",
    "सुरू करा"
  ],
  "About JanSahayak AI": [
    "जनसहायक एआई के बारे में",
    "जनसहायक एआयविषयी"
  ],
  "Our purpose": [
    "हमारा उद्देश्य",
    "आमचा उद्देश"
  ],
  "A student-built HackFusion prototype exploring accessible civic grievance management, accountable AI assistance and transparent public-service workflows.": [
    "छात्रों द्वारा बनाया गया HackFusion प्रोटोटाइप, जो सुलभ शिकायत प्रबंधन, जवाबदेह एआई सहायता और पारदर्शी सार्वजनिक सेवा प्रक्रियाओं पर केंद्रित है।",
    "विद्यार्थ्यांनी तयार केलेला HackFusion प्रोटोटाइप, जो सुलभ तक्रार व्यवस्थापन, उत्तरदायी एआय सहाय्य आणि पारदर्शक सार्वजनिक सेवा प्रक्रियांवर केंद्रित आहे."
  ],
  "Our approach": [
    "हमारा दृष्टिकोण",
    "आमचा दृष्टिकोन"
  ],
  "Human authorization, role-based access, audit history and explicit citizen confirmation are central to the design.": [
    "मानवीय अनुमति, भूमिका-आधारित प्रवेश, ऑडिट इतिहास और स्पष्ट नागरिक पुष्टि डिज़ाइन के केंद्र में हैं।",
    "मानवी अधिकृतता, भूमिका-आधारित प्रवेश, लेखापरीक्षण इतिहास आणि स्पष्ट नागरिक पुष्टी या रचनेच्या केंद्रस्थानी आहेत."
  ],
  "Service boundaries": [
    "सेवा की सीमाएँ",
    "सेवेच्या मर्यादा"
  ],
  "This prototype does not connect to government grievance systems or guarantee a real-world resolution. Historical intelligence is based on synthetic records.": [
    "यह प्रोटोटाइप सरकारी शिकायत प्रणालियों से जुड़ा नहीं है और वास्तविक समाधान की गारंटी नहीं देता। ऐतिहासिक विश्लेषण कृत्रिम रिकॉर्ड पर आधारित है।",
    "हा प्रोटोटाइप सरकारी तक्रार प्रणालींशी जोडलेला नाही आणि प्रत्यक्ष निराकरणाची हमी देत नाही. ऐतिहासिक विश्लेषण कृत्रिम नोंदींवर आधारित आहे."
  ],
  "Frequently asked questions": [
    "अक्सर पूछे जाने वाले प्रश्न",
    "वारंवार विचारले जाणारे प्रश्न"
  ],
  "Contact and support": [
    "संपर्क और सहायता",
    "संपर्क आणि मदत"
  ],
  "Prototype support": [
    "प्रोटोटाइप सहायता",
    "प्रोटोटाइप मदत"
  ],
  "For technical issues, contact the project team through your hackathon coordinator. Include the page name, error message and steps to reproduce, without personal information or tokens. No dedicated support mailbox has been configured.": [
    "तकनीकी समस्याओं के लिए हैकाथॉन समन्वयक के माध्यम से प्रोजेक्ट टीम से संपर्क करें। व्यक्तिगत जानकारी या टोकन के बिना पृष्ठ का नाम, त्रुटि संदेश और समस्या दोहराने के चरण दें। अलग सहायता ईमेल उपलब्ध नहीं है।",
    "तांत्रिक समस्यांसाठी हॅकाथॉन समन्वयकाद्वारे प्रकल्प पथकाशी संपर्क साधा. वैयक्तिक माहिती किंवा टोकन न देता पृष्ठाचे नाव, त्रुटी संदेश आणि समस्या पुन्हा निर्माण करण्याच्या पायऱ्या द्या. स्वतंत्र मदत ईमेल उपलब्ध नाही."
  ],
  "Read common questions": [
    "सामान्य प्रश्न पढ़ें",
    "सामान्य प्रश्न वाचा"
  ],
  "Actual government grievances": [
    "वास्तविक सरकारी शिकायतें",
    "प्रत्यक्ष सरकारी तक्रारी"
  ],
  "Use the official public grievance service for real complaints.": [
    "वास्तविक शिकायतों के लिए आधिकारिक जनशिकायत सेवा उपयोग करें।",
    "प्रत्यक्ष तक्रारींसाठी अधिकृत जनतक्रार सेवा वापरा."
  ],
  "Official CPGRAMS portal": [
    "आधिकारिक CPGRAMS पोर्टल",
    "अधिकृत CPGRAMS पोर्टल"
  ],
  "Official contact information": [
    "आधिकारिक संपर्क जानकारी",
    "अधिकृत संपर्क माहिती"
  ],
  "Track your grievance": [
    "अपनी शिकायत की स्थिति देखें",
    "तुमच्या तक्रारीची स्थिती पहा"
  ],
  "Keep your registration reference ready": [
    "पंजीकरण संदर्भ तैयार रखें",
    "नोंदणी संदर्भ तयार ठेवा"
  ],
  "For privacy, tracking is available only to the account that submitted the complaint. Open your citizen workspace and use My grievances or Find grievance.": [
    "गोपनीयता के लिए स्थिति केवल उस खाते में उपलब्ध है जिसने शिकायत दर्ज की थी। नागरिक कार्यक्षेत्र में मेरी शिकायतें या शिकायत खोजें उपयोग करें।",
    "गोपनीयतेसाठी स्थिती फक्त तक्रार सादर केलेल्या खात्यात उपलब्ध आहे. नागरिक कार्यक्षेत्रात माझ्या तक्रारी किंवा तक्रार शोधा वापरा."
  ],
  "Sign in / open workspace": [
    "साइन इन / कार्यक्षेत्र खोलें",
    "साइन इन / कार्यक्षेत्र उघडा"
  ],
  "Privacy and safe use": [
    "गोपनीयता और सुरक्षित उपयोग",
    "गोपनीयता आणि सुरक्षित वापर"
  ],
  "Use synthetic demonstration information only. Authentication is handled by the configured identity provider. Grievance access is restricted by account permissions. Do not enter confidential documents, identity numbers or passwords. AI processing and analytics are subject to application safeguards; this prototype is not a certified government service.": [
    "केवल कृत्रिम प्रदर्शन जानकारी उपयोग करें। प्रमाणीकरण कॉन्फ़िगर किए गए पहचान प्रदाता द्वारा होता है। शिकायत प्रवेश खाते की अनुमतियों तक सीमित है। गोपनीय दस्तावेज़, पहचान संख्या या पासवर्ड न भरें। एआई प्रसंस्करण और विश्लेषण सुरक्षा उपायों के अधीन हैं; यह प्रमाणित सरकारी सेवा नहीं है।",
    "फक्त कृत्रिम प्रात्यक्षिक माहिती वापरा. प्रमाणीकरण संरचित ओळख प्रदात्याद्वारे होते. तक्रारींचा प्रवेश खात्याच्या परवानग्यांपुरता मर्यादित आहे. गोपनीय दस्तऐवज, ओळख क्रमांक किंवा पासवर्ड भरू नका. एआय प्रक्रिया आणि विश्लेषण सुरक्षा उपायांच्या अधीन आहेत; ही प्रमाणित सरकारी सेवा नाही."
  ],
  "HackFusion demonstration project": [
    "HackFusion प्रदर्शन परियोजना",
    "HackFusion प्रात्यक्षिक प्रकल्प"
  ],
  "Help & FAQ": [
    "सहायता और सामान्य प्रश्न",
    "मदत आणि सामान्य प्रश्न"
  ],
  "Official grievance portal": [
    "आधिकारिक शिकायत पोर्टल",
    "अधिकृत तक्रार पोर्टल"
  ]
});
Object.assign(catalog,{"Department scope":["विभागीय सीमा","विभागीय व्याप्ती"],"All departments (demo access)":["सभी विभाग (प्रदर्शन प्रवेश)","सर्व विभाग (प्रात्यक्षिक प्रवेश)"],"Load departments":["विभाग लोड करें","विभाग लोड करा"],"Staff administration":["कर्मचारी प्रशासन","कर्मचारी प्रशासन"],"Load staff and invitation history":["कर्मचारी और निमंत्रण इतिहास देखें","कर्मचारी आणि आमंत्रण इतिहास पहा"],"Invitation history":["निमंत्रण इतिहास","आमंत्रण इतिहास"],"Staff accounts":["कर्मचारी खाते","कर्मचारी खाती"],"Revoke":["रद्द करें","रद्द करा"],"Revoke invitation?":["निमंत्रण रद्द करें?","आमंत्रण रद्द करायचे?"],"Save scope":["सीमा सहेजें","व्याप्ती जतन करा"],"Deactivate":["निष्क्रिय करें","निष्क्रिय करा"],"Reactivate":["पुनः सक्रिय करें","पुन्हा सक्रिय करा"],"Update staff permissions?":["कर्मचारी अनुमतियाँ बदलें?","कर्मचारी परवानग्या बदलायच्या?"],"Active":["सक्रिय","सक्रिय"],"Inactive":["निष्क्रिय","निष्क्रिय"],"Previous page":["पिछला पृष्ठ","मागील पृष्ठ"],"Next page":["अगला पृष्ठ","पुढील पृष्ठ"],"Page":["पृष्ठ","पृष्ठ"],"Clarification history":["स्पष्टीकरण इतिहास","स्पष्टीकरण इतिहास"],"Awaiting response":["उत्तर लंबित","उत्तर प्रलंबित"],"Sign-in could not be completed. Please sign in again.":["साइन इन पूरा नहीं हुआ। दोबारा साइन इन करें।","साइन इन पूर्ण झाले नाही. पुन्हा साइन इन करा."]});
Object.assign(catalog,{"Retry advisory processing":["सलाह प्रक्रिया फिर चलाएँ","सल्ला प्रक्रिया पुन्हा चालवा"],"Assignment":["आवंटन","वाटप"],"Acknowledged":["स्वीकृत","स्वीकारले"],"Awaiting acknowledgement":["स्वीकृति लंबित","स्वीकृती प्रलंबित"],"Not designated":["नियुक्त नहीं","नियुक्त नाही"],"Completed work orders":["पूर्ण कार्य आदेश","पूर्ण कार्य आदेश"],"Select graph node":["ग्राफ नोड चुनें","आलेख नोड निवडा"],"All nodes":["सभी नोड","सर्व नोड"],"Showing relationships":["संबंध दिखाए जा रहे हैं","संबंध दर्शविले"],"Synthetic historical relationships; not verified causation.":["कृत्रिम ऐतिहासिक संबंध; कारण सिद्ध नहीं।","कृत्रिम ऐतिहासिक संबंध; कारण सिद्ध नाही."],"Daily capacity":["दैनिक क्षमता","दैनिक क्षमता"],"Queue clearance days":["कतार समाप्ति के दिन","रांग पूर्ण होण्याचे दिवस"],"Initial queue service days":["प्रारंभिक कतार सेवा दिन","प्रारंभिक रांग सेवा दिवस"],"Scenario at risk":["परिदृश्य जोखिम में","परिस्थिती धोक्यात"],"Scenario on track":["परिदृश्य सही मार्ग पर","परिस्थिती योग्य मार्गावर"],"Staffing sensitivity":["कर्मचारी संख्या का प्रभाव","कर्मचारी संख्येचा परिणाम"],"Staff":["कर्मचारी","कर्मचारी"],"Net daily clearance":["शुद्ध दैनिक निपटान","निव्वळ दैनिक निपटारा"],"Analysis period":["विश्लेषण अवधि","विश्लेषण कालावधी"],"Load service health":["सेवा स्थिति देखें","सेवा स्थिती पहा"],"Service health":["सेवा स्थिति","सेवा स्थिती"],"Configured (not tested)":["कॉन्फ़िगर किया (परीक्षण नहीं)","संरचित (चाचणी नाही)"],"Not configured":["कॉन्फ़िगर नहीं","संरचित नाही"],"Worker":["कार्यकर्ता","कार्यकर्ता"],"Oldest due event":["सबसे पुरानी लंबित घटना","सर्वांत जुनी प्रलंबित घटना"],"Department workload":["विभागीय कार्यभार","विभागीय कार्यभार"],"Count":["संख्या","संख्या"],"recommendation":["सिफारिश","शिफारस"],"classification":["वर्गीकरण","वर्गीकरण"],"retrieval":["साक्ष्य खोज","पुरावे शोध"],"verification":["सत्यापन","पडताळणी"],"risk":["जोखिम","धोका"],"policy":["नीति","धोरण"]});
Object.assign(catalog,{"Apply search and filters":["खोज और फ़िल्टर लागू करें","शोध आणि गाळणी लागू करा"],"Mark as read":["पढ़ा हुआ चिह्नित करें","वाचलेले म्हणून चिन्हांकित करा"],"No notifications loaded.":["कोई सूचना लोड नहीं है।","सूचना लोड झालेल्या नाहीत."],"read":["पढ़ा गया","वाचले"],"Choose a task to get started. Your access is determined by your account permissions.":["शुरू करने के लिए कार्य चुनें। प्रवेश खाते की अनुमतियों पर आधारित है।","सुरू करण्यासाठी कार्य निवडा. प्रवेश खात्याच्या परवानग्यांवर आधारित आहे."],"Search loaded records":["लोड रिकॉर्ड खोजें","लोड केलेल्या नोंदी शोधा"],"Categories unavailable. Retry loading categories before submitting.":["श्रेणियाँ उपलब्ध नहीं हैं। भेजने से पहले फिर लोड करें।","श्रेणी उपलब्ध नाहीत. सादर करण्यापूर्वी पुन्हा लोड करा."],"Your complaint has been submitted. Keep the tracking reference for future updates.":["शिकायत दर्ज हो गई है। अपडेट के लिए संदर्भ रखें।","तक्रार सादर झाली आहे. अद्यतनांसाठी संदर्भ जतन करा."],"No grievances loaded. Register a complaint or refresh your list.":["कोई शिकायत लोड नहीं है। शिकायत दर्ज करें या सूची रीफ्रेश करें।","तक्रारी लोड झालेल्या नाहीत. तक्रार नोंदवा किंवा यादी पुन्हा लोड करा."],"View resolution / clarification":["समाधान / स्पष्टीकरण देखें","निराकरण / स्पष्टीकरण पहा"],"Select grievance":["शिकायत चुनें","तक्रार निवडा"],"Hotspot groups":["हॉटस्पॉट समूह","हॉटस्पॉट गट"],"Graph relationships":["ग्राफ संबंध","आलेख संबंध"],"Anomaly candidates":["संभावित विसंगतियाँ","संभाव्य विसंगती"],"Source":["स्रोत","स्रोत"],"Related entity":["संबंधित इकाई","संबंधित घटक"],"Reports":["रिपोर्ट","अहवाल"],"Root-cause hypotheses and anomaly candidates":["संभावित मूल कारण और विसंगतियाँ","संभाव्य मूळ कारणे आणि विसंगती"],"Historical synthetic evidence only. Decisions do not authorize execution.":["केवल कृत्रिम ऐतिहासिक साक्ष्य। निर्णय कार्यवाही अधिकृत नहीं करते।","केवळ कृत्रिम ऐतिहासिक पुरावे. निर्णय कार्यवाही अधिकृत करत नाहीत."],"No candidates.":["कोई संभावित परिणाम नहीं।","संभाव्य निकाल नाहीत."],"Requires dedicated recovery permission. Retry only after the underlying failure is resolved.":["पुनर्प्राप्ति अनुमति आवश्यक है। त्रुटि दूर होने के बाद पुनः प्रयास करें।","पुनर्प्राप्ती परवानगी आवश्यक आहे. त्रुटी दूर झाल्यानंतर पुन्हा प्रयत्न करा."],"Retry event":["घटना फिर चलाएँ","घटना पुन्हा चालवा"],"Select a grievance in Department execution before coordinating.":["समन्वय से पहले विभागीय कार्यवाही में शिकायत चुनें।","समन्वयापूर्वी विभागीय कार्यवाहीत तक्रार निवडा."],"No eligible officers available.":["कोई योग्य अधिकारी उपलब्ध नहीं है।","पात्र अधिकारी उपलब्ध नाहीत."],"Escalation requires an overdue incomplete prerequisite and does not unblock execution.":["एस्केलेशन के लिए समयसीमा पार अधूरा पूर्वकार्य आवश्यक है। इससे कार्यवाही की रोक नहीं हटती।","पुढे पाठवण्यासाठी मुदतबाह्य अपूर्ण पूर्वकाम आवश्यक आहे. यामुळे कार्यवाहीवरील अडथळा दूर होत नाही."],"Requeue this failed event?":["विफल घटना फिर कतार में डालें?","अयशस्वी घटना पुन्हा रांगेत टाकायची?"]});
Object.assign(catalog,{"Reassign officer":["अधिकारी पुनः नियुक्त करें","अधिकारी पुन्हा नियुक्त करा"],"Add evidence":["साक्ष्य जोड़ें","पुरावा जोडा"],"Remove evidence":["साक्ष्य हटाएँ","पुरावा काढा"],"staff queue updated":["कर्मचारी कतार अपडेट हुई","कर्मचारी रांग अद्ययावत झाली"]});
Object.assign(catalog,{"Advisory processing failed. Use retry or manual review.":["सलाह प्रक्रिया विफल। फिर प्रयास करें या मानवीय समीक्षा करें।","सल्ला प्रक्रिया अयशस्वी. पुन्हा प्रयत्न करा किंवा मानवी पुनरावलोकन करा."],"Operational failures and pending events":["संचालन विफलताएँ और लंबित घटनाएँ","कार्यसंचालनातील अयशस्वी व प्रलंबित घटना"],"Load operational details":["संचालन विवरण देखें","कार्यसंचालन तपशील पहा"],"Type":["प्रकार","प्रकार"],"Date":["तिथि","दिनांक"],"Due":["देय","देय"]});
Object.assign(catalog,{"Your session expired. Sign in again.":["सत्र समाप्त हो गया। दोबारा साइन इन करें।","सत्र संपले. पुन्हा साइन इन करा."],"Your account does not have permission for this action.":["इस कार्य की अनुमति नहीं है।","या कृतीची परवानगी नाही."],"State changed. Reload the record before retrying.":["स्थिति बदल गई। फिर प्रयास से पहले रिकॉर्ड लोड करें।","स्थिती बदलली. पुन्हा प्रयत्नापूर्वी नोंद लोड करा."],"Service temporarily unavailable. Try again later.":["सेवा अस्थायी रूप से अनुपलब्ध है। बाद में प्रयास करें।","सेवा तात्पुरती अनुपलब्ध आहे. नंतर प्रयत्न करा."]});
Object.assign(catalog,{"Cross-department support":["अंतर-विभागीय सहायता","आंतरविभागीय सहाय्य"],"A primary department requests support; the receiving department accepts using its own permissions.":["मुख्य विभाग सहायता माँगता है; सहायक विभाग अपनी अनुमतियों से स्वीकार करता है।","मुख्य विभाग सहाय्य मागतो; सहाय्यक विभाग स्वतःच्या परवानग्यांनी स्वीकारतो."],"Refresh requests":["अनुरोध रीफ्रेश करें","विनंत्या पुन्हा लोड करा"],"Request departmental support":["विभागीय सहायता माँगें","विभागीय सहाय्य मागा"],"Support requests":["सहायता अनुरोध","सहाय्य विनंत्या"],"Accept support request":["सहायता अनुरोध स्वीकार करें","सहाय्य विनंती स्वीकारा"],"Create supporting work order":["सहायक कार्य आदेश बनाएँ","सहाय्यक कार्य आदेश तयार करा"],"suggested":["प्रस्तावित","सुचविलेले"],"confirmed":["पुष्टि हुई","पुष्टी झाली"]});
Object.assign(catalog,{"Cancel support request":["सहायता अनुरोध रद्द करें","सहाय्य विनंती रद्द करा"],"Cancel support request?":["सहायता अनुरोध रद्द करें?","सहाय्य विनंती रद्द करायची?"],"Pending or unfinished departmental support":["लंबित या अधूरी विभागीय सहायता","प्रलंबित किंवा अपूर्ण विभागीय सहाय्य"],"cancelled":["रद्द","रद्द"]});
Object.assign(catalog,{"Gemini unavailable — local evidence only":["जेमिनी उपलब्ध नहीं — केवल स्थानीय साक्ष्य","जेमिनी उपलब्ध नाही — फक्त स्थानिक पुरावे"],"last request succeeded":["अंतिम अनुरोध सफल","शेवटची विनंती यशस्वी"],"last request failed":["अंतिम अनुरोध विफल","शेवटची विनंती अयशस्वी"],"unconfirmed":["अपुष्ट","अपुष्ट"]});
Object.assign(catalog,{"Review status":["समीक्षा स्थिति","पुनरावलोकन स्थिती"],"Review reason (required)":["समीक्षा कारण (आवश्यक)","पुनरावलोकन कारण (आवश्यक)"],"Record advisory review?":["सलाहकारी समीक्षा दर्ज करें?","सल्लागार पुनरावलोकन नोंदवायचे?"],"review recurring reports":["बार-बार आने वाली रिपोर्ट की समीक्षा","वारंवार येणाऱ्या अहवालांचे पुनरावलोकन"],"investigate":["जाँच करें","तपास करा"],"dismiss":["खारिज करें","फेटाळा"],"unreviewed":["समीक्षा नहीं हुई","पुनरावलोकन झालेले नाही"],"Forecast":["पूर्वानुमान","अंदाज"],"Budget":["बजट","अर्थसंकल्प"],"unavailable":["अनुपलब्ध","अनुपलब्ध"],"Selected work order":["चुना कार्य आदेश","निवडलेला कार्य आदेश"],"Select an order above":["ऊपर से कार्य आदेश चुनें","वरील कार्य आदेश निवडा"],"Registration progress":["पंजीकरण प्रगति","नोंदणी प्रगती"],"evidence sufficient":["साक्ष्य पर्याप्त","पुरावे पुरेसे"],"evidence insufficient":["साक्ष्य अपर्याप्त","पुरावे अपुरे"],"routing incorrect":["गलत आवंटन","चुकीचे वाटप"],"other":["अन्य","इतर"],"root cause candidates":["संभावित मूल कारण","संभाव्य मूळ कारणे"],"anomaly candidates":["संभावित विसंगतियाँ","संभाव्य विसंगती"],"Recovery mode":["पुनर्प्राप्ति मोड","पुनर्प्राप्ती पद्धत"],"Trace reference":["ट्रेस संदर्भ","ट्रेस संदर्भ"],"local":["स्थानीय","स्थानिक"],"durable":["स्थायी","टिकाऊ"],"local fallback":["स्थानीय वैकल्पिक प्रक्रिया","स्थानिक पर्यायी प्रक्रिया"],"Synthetic historical evidence only; not proof of current conditions":["केवल कृत्रिम ऐतिहासिक साक्ष्य; वर्तमान स्थिति का प्रमाण नहीं","केवळ कृत्रिम ऐतिहासिक पुरावे; सध्याच्या स्थितीचा पुरावा नाही"],"Protected case; retrieval suppressed":["संरक्षित मामला; खोज बंद","संरक्षित प्रकरण; शोध बंद"],"Insufficient data":["अपर्याप्त डेटा","अपुरा डेटा"],"Open overview":["अवलोकन खोलें","आढावा उघडा"],"Open register":["पंजीकरण खोलें","नोंदणी उघडा"],"Open tracking":["ट्रैकिंग खोलें","मागोवा उघडा"],"Open profile":["प्रोफ़ाइल खोलें","प्रोफाइल उघडा"],"Open notifications":["सूचनाएँ खोलें","सूचना उघडा"],"Open queue":["कतार खोलें","रांग उघडा"],"Open intelligence":["विश्लेषण खोलें","विश्लेषण उघडा"],"Open reviews":["समीक्षा खोलें","पुनरावलोकन उघडा"],"Open lifecycle":["जीवनचक्र खोलें","जीवनचक्र उघडा"],"Open execution":["कार्यवाही खोलें","कार्यवाही उघडा"],"Open coordination":["समन्वय खोलें","समन्वय उघडा"],"Open operations":["संचालन खोलें","कार्यसंचालन उघडा"],"Open invitations":["निमंत्रण खोलें","आमंत्रणे उघडा"],"Open analytics":["विश्लेषण खोलें","विश्लेषण उघडा"],"Open simulation":["सिमुलेशन खोलें","अनुकरण उघडा"],"Open recovery":["पुनर्प्राप्ति खोलें","पुनर्प्राप्ती उघडा"]});
Object.assign(catalog,{"Agentic civic intelligence · Human-governed":["एजेंटिक नागरिक बुद्धिमत्ता · मानव नियंत्रण","एजंटिक नागरी बुद्धिमत्ता · मानवी नियंत्रण"],"One conversation. Coordinated action.":["एक संवाद। समन्वित कार्यवाही।","एक संवाद. समन्वित कृती."],"Describe a civic issue, follow the recorded agent workflow, and track human-authorized resolution across departments.":["नागरिक समस्या बताएं, एजेंट कार्यप्रवाह और विभागीय समाधान देखें।","नागरी समस्या सांगा, एजंट कार्यप्रवाह आणि विभागीय निराकरण पहा."],"Synthetic demonstration":["कृत्रिम प्रदर्शन","कृत्रिम प्रात्यक्षिक"],"Conversational intake":["संवाद आधारित पंजीकरण","संवादाधारित नोंदणी"],"Agent review workspace":["एजेंट समीक्षा कार्यक्षेत्र","एजंट पुनरावलोकन कार्यक्षेत्र"],"Intelligent execution":["बुद्धिमान कार्यवाही","बुद्धिमान कार्यवाही"],"AI command center":["एआई नियंत्रण केंद्र","एआय नियंत्रण केंद्र"],"Citizen assistant":["नागरिक सहायक","नागरिक सहाय्यक"],"Workflow architecture — illustrative":["कार्यप्रवाह संरचना — उदाहरण","कार्यप्रवाह रचना — उदाहरण"],"Recorded agent stages":["दर्ज एजेंट चरण","नोंदवलेले एजंट टप्पे"],"Human-governed":["मानव नियंत्रित","मानवी नियंत्रित"],"Design stage":["डिज़ाइन चरण","रचना टप्पा"],"Not recorded":["दर्ज नहीं","नोंद नाही"],"Human authorization required before execution":["कार्यवाही से पहले मानव अनुमति आवश्यक","कार्यवाहीपूर्वी मानवी परवानगी आवश्यक"],"Validate category and required details":["श्रेणी और आवश्यक विवरण जांचें","श्रेणी आणि आवश्यक तपशील तपासा"],"Check policy and protected-case constraints":["नीति और संरक्षित मामले की सीमाएं जांचें","धोरण आणि संरक्षित प्रकरण मर्यादा तपासा"],"Retrieve relevant synthetic historical evidence":["संबंधित कृत्रिम ऐतिहासिक साक्ष्य खोजें","संबंधित कृत्रिम ऐतिहासिक पुरावे शोधा"],"Check source integrity":["स्रोत की अखंडता जांचें","स्रोताची अखंडता तपासा"],"Evaluate SLA risk":["समयसीमा जोखिम जांचें","मुदतीचा धोका तपासा"],"Prepare an advisory recommendation":["सलाह तैयार करें","सल्ला तयार करा"],"JanSahayak assistant":["जनसहायक सहायक","जनसहायक सहाय्यक"],"Local assistance · No external complaint processing":["स्थानीय सहायता · बाहरी प्रसंस्करण नहीं","स्थानिक सहाय्य · बाह्य प्रक्रिया नाही"],"Describe a civic issue in your own words. I can suggest a category and guide you to a draft. You remain in control.":["समस्या अपने शब्दों में बताएं। श्रेणी सुझाई जाएगी और मसौदा बनाने में सहायता मिलेगी। निर्णय आपका है।","समस्या आपल्या शब्दांत सांगा. श्रेणी सुचवली जाईल आणि मसुदा तयार करण्यास मदत मिळेल. निर्णय आपला आहे."],"Start conversational intake":["संवाद शुरू करें","संवाद सुरू करा"],"Hide conversational assistant":["संवाद सहायक छिपाएं","संवाद सहाय्यक लपवा"],"Describe the issue in your own words.":["समस्या अपने शब्दों में बताएं।","समस्या आपल्या शब्दांत सांगा."],"Where did the issue occur?":["समस्या कहां हुई?","समस्या कुठे घडली?"],"Choose or confirm the suggested category.":["सुझाई श्रेणी चुनें या पुष्टि करें।","सुचवलेली श्रेणी निवडा किंवा पुष्टी करा."],"Review your details and save the draft.":["विवरण जांचें और मसौदा सहेजें।","तपशील तपासा आणि मसुदा जतन करा."],"Your issue message":["आपकी समस्या","आपली समस्या"],"Your locality message":["आपका स्थान","आपले ठिकाण"],"Type your message…":["संदेश लिखें…","संदेश लिहा…"],"Send to assistant":["सहायक को भेजें","सहाय्यकाला पाठवा"],"Analyzing details…":["विवरण का विश्लेषण…","तपशीलांचे विश्लेषण…"],"SLA days":["समयसीमा दिन","मुदतीचे दिवस"],"Protected review":["संरक्षित समीक्षा","संरक्षित पुनरावलोकन"],"No confident match. Choose a category manually.":["विश्वसनीय मिलान नहीं। श्रेणी स्वयं चुनें।","विश्वसनीय जुळणी नाही. श्रेणी स्वतः निवडा."],"Category selected. Review the editable draft below before saving.":["श्रेणी चुनी गई। मसौदा सहेजने से पहले जांचें।","श्रेणी निवडली. मसुदा जतन करण्यापूर्वी तपासा."],"Edit issue message":["समस्या संदेश बदलें","समस्या संदेश बदला"],"Refresh suggestions":["सुझाव फिर देखें","सूचना पुन्हा पहा"],"View agent progress":["एजेंट प्रगति देखें","एजंट प्रगती पहा"],"Agent processing and case progress":["एजेंट और मामले की प्रगति","एजंट आणि प्रकरण प्रगती"],"Refreshes from recorded server state every 12 seconds while open.":["खुला रहने पर हर 12 सेकंड में सर्वर स्थिति अपडेट।","उघडे असताना दर 12 सेकंदांनी सर्व्हर स्थिती अद्ययावत."],"Waiting for recorded progress…":["दर्ज प्रगति की प्रतीक्षा…","नोंदवलेल्या प्रगतीची प्रतीक्षा…"],"Planning agent · Advisory":["योजना एजेंट · सलाह","नियोजन एजंट · सल्ला"],"Recommended next actions":["अनुशंसित अगली कार्यवाही","सुचवलेली पुढील कृती"],"Confirm approved assignment":["स्वीकृत आवंटन की पुष्टि","मंजूर वाटपाची पुष्टी"],"Designate an eligible officer":["योग्य अधिकारी नियुक्त करें","पात्र अधिकारी नियुक्त करा"],"Obtain officer acknowledgement":["अधिकारी स्वीकृति प्राप्त करें","अधिकाऱ्याची स्वीकृती मिळवा"],"Complete departmental support":["विभागीय सहायता पूरी करें","विभागीय सहाय्य पूर्ण करा"],"Review work order dependencies":["कार्य आदेश निर्भरता जांचें","कार्य आदेश अवलंबित्व तपासा"],"Prepare an inspection work order":["निरीक्षण कार्य आदेश तैयार करें","तपासणी कार्य आदेश तयार करा"],"Complete outstanding work orders":["बाकी कार्य आदेश पूरे करें","उर्वरित कार्य आदेश पूर्ण करा"],"Prepare resolution evidence":["समाधान साक्ष्य तैयार करें","निराकरण पुरावे तयार करा"],"Submit resolution for independent review":["स्वतंत्र समीक्षा के लिए समाधान भेजें","स्वतंत्र पुनरावलोकनासाठी निराकरण पाठवा"],"Use suggested work-order draft":["सुझाया कार्य आदेश मसौदा उपयोग करें","सुचवलेला कार्य आदेश मसुदा वापरा"],"Inspect and verify reported issue":["समस्या का निरीक्षण और सत्यापन","समस्येची तपासणी व पडताळणी"],"Review the approved grievance, verify the reported conditions using authorized procedures, record findings and provide evidence for independent resolution review.":["स्वीकृत शिकायत जांचें, अधिकृत प्रक्रिया से स्थिति सत्यापित करें, निष्कर्ष और साक्ष्य दर्ज करें।","मंजूर तक्रार तपासा, अधिकृत प्रक्रियेने परिस्थिती पडताळा, निष्कर्ष व पुरावे नोंदवा."],"No work order or assignment is executed without your confirmation.":["पुष्टि के बिना कोई कार्य आदेश या आवंटन नहीं होगा।","पुष्टीशिवाय कोणताही कार्य आदेश किंवा वाटप होणार नाही."],"External AI · Synthetic data only":["बाहरी एआई · केवल कृत्रिम डेटा","बाह्य एआय · फक्त कृत्रिम डेटा"],"Recorded workflow and service observations. Refreshes every 20 seconds while open.":["दर्ज कार्यप्रवाह और सेवा अवलोकन। हर 20 सेकंड में अपडेट।","नोंदवलेले कार्यप्रवाह आणि सेवा निरीक्षण. दर 20 सेकंदांनी अद्ययावत."],"Workflow runs":["कार्यप्रवाह रन","कार्यप्रवाह रन"],"Pending events":["लंबित घटनाएं","प्रलंबित घटना"],"Failed workflows":["विफल कार्यप्रवाह","अयशस्वी कार्यप्रवाह"],"Describe an issue and review your draft.":["समस्या बताएं और मसौदा जांचें।","समस्या सांगा आणि मसुदा तपासा."],"Review recorded evidence and authorize next steps.":["दर्ज साक्ष्य जांचें और अगली कार्यवाही अधिकृत करें।","नोंदवलेले पुरावे तपासा आणि पुढील कृती अधिकृत करा."],"Turn approved cases into coordinated work.":["स्वीकृत मामलों में समन्वित कार्यवाही करें।","मंजूर प्रकरणांवर समन्वित कृती करा."],"Monitor recorded workflow and service health.":["दर्ज कार्यप्रवाह और सेवा स्थिति देखें।","नोंदवलेले कार्यप्रवाह आणि सेवा स्थिती पहा."]});
Object.assign(catalog,{"Public grievance and citizen services":["जन शिकायत और नागरिक सेवाएँ","जन तक्रार आणि नागरिक सेवा"],"Public Grievance Redressal System":["जन शिकायत निवारण प्रणाली","जन तक्रार निवारण प्रणाली"],"Accessible services · Transparent resolution":["सुलभ सेवाएँ · पारदर्शी समाधान","सुलभ सेवा · पारदर्शक निराकरण"],"Your concerns. Our shared responsibility.":["आपकी समस्याएँ। हमारी साझा जिम्मेदारी।","आपल्या समस्या. आपली सामायिक जबाबदारी."],"Submit a civic grievance, receive assistance in your preferred language and follow its progress from registration to resolution.":["नागरिक शिकायत दर्ज करें, अपनी पसंदीदा भाषा में सहायता लें और पंजीकरण से समाधान तक प्रगति देखें।","नागरी तक्रार नोंदवा, आपल्या पसंतीच्या भाषेत सहाय्य मिळवा आणि नोंदणीपासून निराकरणापर्यंत प्रगती पहा."],"Quick services":["त्वरित सेवाएँ","जलद सेवा"],"Describe your concern and confirm your application.":["अपनी समस्या बताएं और आवेदन की पुष्टि करें।","आपली समस्या सांगा आणि अर्जाची पुष्टी करा."],"View the status of a submitted grievance.":["दर्ज शिकायत की स्थिति देखें।","नोंदवलेल्या तक्रारीची स्थिती पहा."],"Find answers and guidance for using the portal.":["पोर्टल के उपयोग के लिए उत्तर और मार्गदर्शन प्राप्त करें।","पोर्टल वापरण्यासाठी उत्तरे आणि मार्गदर्शन मिळवा."],"Choose a service area to begin your grievance.":["शिकायत शुरू करने के लिए सेवा क्षेत्र चुनें।","तक्रार सुरू करण्यासाठी सेवा क्षेत्र निवडा."],"Four simple steps to register and follow your grievance.":["शिकायत दर्ज करने और उसकी प्रगति देखने के चार सरल चरण।","तक्रार नोंदवण्यासाठी आणि मागोवा घेण्यासाठी चार सोपे टप्पे."],"Intelligent assistance":["बुद्धिमान सहायता","बुद्धिमान सहाय्य"],"Support at every step":["हर कदम पर सहायता","प्रत्येक टप्प्यावर सहाय्य"],"Get category suggestions, clear status updates and coordinated review. Authorized staff remain responsible for decisions.":["श्रेणी सुझाव, स्पष्ट स्थिति अपडेट और समन्वित समीक्षा प्राप्त करें। निर्णयों की जिम्मेदारी अधिकृत कर्मचारियों की है।","श्रेणी सूचना, स्पष्ट स्थिती आणि समन्वित पुनरावलोकन मिळवा. निर्णयांसाठी अधिकृत कर्मचारी जबाबदार आहेत."],"Staff access":["कर्मचारी प्रवेश","कर्मचारी प्रवेश"],"Separate workspaces for authorized grievance officers, departments and administrators.":["अधिकृत शिकायत अधिकारियों, विभागों और प्रशासकों के लिए अलग कार्यक्षेत्र।","अधिकृत तक्रार अधिकारी, विभाग आणि प्रशासकांसाठी स्वतंत्र कार्यक्षेत्र."],"Independent student-developed HackFusion project":["स्वतंत्र छात्र-विकसित HackFusion परियोजना","स्वतंत्र विद्यार्थी-विकसित HackFusion प्रकल्प"],"Use demonstration data only. For actual grievances, use the official public grievance service.":["केवल प्रदर्शन डेटा का उपयोग करें। वास्तविक शिकायतों के लिए आधिकारिक जन शिकायत सेवा का उपयोग करें।","फक्त प्रात्यक्षिक डेटा वापरा. वास्तविक तक्रारींसाठी अधिकृत जन तक्रार सेवा वापरा."],"JanSahayak AI is an independent student project for demonstration. Use CPGRAMS for actual government grievances.":["जनसहायक एआई एक स्वतंत्र छात्र प्रात्यक्षिक परियोजना है। वास्तविक सरकारी शिकायतों के लिए CPGRAMS का उपयोग करें।","जनसहायक एआय स्वतंत्र विद्यार्थी प्रात्यक्षिक प्रकल्प आहे. वास्तविक सरकारी तक्रारींसाठी CPGRAMS वापरा."],"Need help choosing a category?":["श्रेणी चुनने में सहायता चाहिए?","श्रेणी निवडण्यासाठी मदत हवी आहे?"],"Enter your complaint above and get a suggested service category. You can always choose a category yourself.":["ऊपर शिकायत लिखें और सेवा श्रेणी का सुझाव प्राप्त करें। आप स्वयं भी श्रेणी चुन सकते हैं।","वरील तक्रार लिहा आणि सेवा श्रेणीची सूचना मिळवा. आपण स्वतःही श्रेणी निवडू शकता."],"Suggest category":["श्रेणी सुझाएँ","श्रेणी सुचवा"],"Check the selected category before saving.":["सहेजने से पहले चुनी गई श्रेणी जांचें।","जतन करण्यापूर्वी निवडलेली श्रेणी तपासा."],"Complete the details below. Review your draft before submitting your grievance.":["नीचे दिए गए विवरण भरें। शिकायत भेजने से पहले मसौदा जांचें।","खालील तपशील भरा. तक्रार पाठवण्यापूर्वी मसुदा तपासा."],"Hide progress details":["प्रगति विवरण छिपाएँ","प्रगती तपशील लपवा"],"Use your separate staff account and enter the invitation code provided by your administrator. Registration does not grant staff permissions.":["अपने अलग कर्मचारी खाते और प्रशासक द्वारा दिए गए निमंत्रण कोड का उपयोग करें। केवल पंजीकरण से कर्मचारी अनुमतियाँ नहीं मिलतीं।","आपले स्वतंत्र कर्मचारी खाते आणि प्रशासकाने दिलेला आमंत्रण कोड वापरा. केवळ नोंदणीने कर्मचारी परवानग्या मिळत नाहीत."],"Opening your dashboard…":["आपका डैशबोर्ड खुल रहा है…","आपला डॅशबोर्ड उघडत आहे…"],"No dashboard permissions assigned. Contact your administrator.":["डैशबोर्ड की अनुमति नहीं है। प्रशासक से संपर्क करें।","डॅशबोर्डची परवानगी नाही. प्रशासकाशी संपर्क साधा."],"Access denied or service unavailable":["प्रवेश अस्वीकृत या सेवा अनुपलब्ध","प्रवेश नाकारला किंवा सेवा अनुपलब्ध"],"Access token":["एक्सेस टोकन","प्रवेश टोकन"],"Action completed successfully.":["कार्यवाही सफल हुई।","कृती यशस्वी झाली."],"Advisory recommendations":["सलाहकारी सुझाव","सल्लागार सूचना"],"Aggregate knowledge graph":["समेकित ज्ञान ग्राफ","एकत्रित ज्ञान आलेख"],"Blocked by dependencies":["निर्भरता के कारण रुका","अवलंबित्वामुळे थांबले"],"Category":["श्रेणी","श्रेणी"],"Confirm assignment":["आवंटन की पुष्टि करें","वाटपाची पुष्टी करा"],"Confirm assignment or coordination action?":["आवंटन या समन्वय कार्यवाही की पुष्टि करें?","वाटप किंवा समन्वय कृतीची पुष्टी करायची?"],"Connect":["जोड़ें","जोडा"],"Create work order":["कार्य आदेश बनाएँ","कार्य आदेश तयार करा"],"Decision reason":["निर्णय का कारण","निर्णयाचे कारण"],"Department execution":["विभागीय कार्यवाही","विभागीय कार्यवाही"],"Description":["विवरण","वर्णन"],"Execute approved assignment?":["स्वीकृत आवंटन लागू करें?","मंजूर वाटप लागू करायचे?"],"Filter graph":["ग्राफ फ़िल्टर करें","आलेख गाळा"],"Get recommendation":["सुझाव प्राप्त करें","सूचना मिळवा"],"Historical unresolved workload":["ऐतिहासिक लंबित कार्यभार","ऐतिहासिक प्रलंबित कार्यभार"],"Hotspots":["समस्या-प्रवण क्षेत्र","समस्या-प्रवण क्षेत्रे"],"Human review queue":["मानवीय समीक्षा कतार","मानवी पुनरावलोकन रांग"],"Instructions":["निर्देश","सूचना"],"Language":["भाषा","भाषा"],"Load advisory intelligence":["सलाहकारी विश्लेषण देखें","सल्लागार विश्लेषण पहा"],"Load aggregate report":["समेकित रिपोर्ट देखें","एकत्रित अहवाल पहा"],"Load categories":["श्रेणियाँ लोड करें","श्रेणी लोड करा"],"Load timeline":["समयरेखा देखें","कालरेषा पहा"],"Loading…":["लोड हो रहा है…","लोड होत आहे…"],"Locality":["स्थान","ठिकाण"],"New draft":["नया मसौदा","नवीन मसुदा"],"No open dependencies":["कोई लंबित निर्भरता नहीं","प्रलंबित अवलंबित्व नाही"],"No scenario result.":["परिदृश्य परिणाम नहीं।","परिदृश्य निकाल नाही."],"Notifications":["सूचनाएँ","सूचना"],"Public grievance services":["जन शिकायत सेवाएँ","सार्वजनिक तक्रार सेवा"],"Reason code":["कारण कोड","कारण कोड"],"Refresh notifications":["सूचनाएँ अपडेट करें","सूचना अद्ययावत करा"],"Refresh queue":["कतार अपडेट करें","रांग अद्ययावत करा"],"Refresh work orders":["कार्य आदेश अपडेट करें","कार्य आदेश अद्ययावत करा"],"Run scenario":["परिदृश्य चलाएँ","परिदृश्य चालवा"],"Select order":["आदेश चुनें","आदेश निवडा"],"Sign out":["साइन आउट","साइन आउट"],"Submit this action?":["यह कार्यवाही भेजें?","ही कृती पाठवायची?"],"Submit this human decision?":["यह मानवीय निर्णय भेजें?","हा मानवी निर्णय पाठवायचा?"],"Synthetic historical analytics":["कृत्रिम ऐतिहासिक विश्लेषण","कृत्रिम ऐतिहासिक विश्लेषण"],"Update work order? Server checks dependencies.":["कार्य आदेश अपडेट करें? सर्वर निर्भरता जांचता है।","कार्य आदेश अद्ययावत करायचा? सर्व्हर अवलंबित्व तपासतो."],"What-if simulation — no live changes":["परिदृश्य अनुकरण — वास्तविक बदलाव नहीं","परिदृश्य अनुकरण — प्रत्यक्ष बदल नाहीत"],"Work order title":["कार्य आदेश शीर्षक","कार्य आदेश शीर्षक"],"Workspace menu":["कार्यक्षेत्र मेनू","कार्यक्षेत्र मेनू"],"Officer workspace":["अधिकारी कार्यक्षेत्र","अधिकारी कार्यक्षेत्र"],"Citizen portal":["नागरिक पोर्टल","नागरिक पोर्टल"],"Department coordination":["विभागीय समन्वय","विभागीय समन्वय"],"District analytics":["जिला विश्लेषण","जिल्हा विश्लेषण"],"Invalid, expired, already used, or wrong-role invitation. Ask your administrator for a new code.":["निमंत्रण अमान्य, समाप्त, पहले उपयोग किया गया या गलत भूमिका का है। नया कोड प्रशासक से लें।","आमंत्रण अवैध, कालबाह्य, वापरलेले किंवा चुकीच्या भूमिकेचे आहे. प्रशासकाकडून नवीन कोड घ्या."],"Use a separate account without a citizen profile.":["नागरिक प्रोफ़ाइल रहित अलग खाते का उपयोग करें।","नागरिक प्रोफाइल नसलेले स्वतंत्र खाते वापरा."],"Enter your name before saving the complaint.":["शिकायत सहेजने से पहले अपना नाम लिखें।","तक्रार जतन करण्यापूर्वी आपले नाव लिहा."],"Potholes / damaged roads":["गड्ढे / क्षतिग्रस्त सड़कें","खड्डे / खराब रस्ते"],"Footpath / sidewalk damage":["फुटपाथ क्षति","पदपथाचे नुकसान"],"Pipeline leakage":["पाइपलाइन रिसाव","पाइपलाइन गळती"],"Irregular water supply":["अनियमित जल आपूर्ति","अनियमित पाणीपुरवठा"],"Water quality concern":["पानी की गुणवत्ता संबंधी समस्या","पाण्याच्या गुणवत्तेची समस्या"],"Missed waste collection":["कचरा संग्रह नहीं हुआ","कचरा संकलन झाले नाही"],"Open dumping / litter":["खुले में कचरा फेंकना","उघड्यावर कचरा टाकणे"],"Blocked drainage":["बंद नाली","तुंबलेले गटार"],"Streetlight not working":["स्ट्रीट लाइट खराब","पथदिवा बंद"],"Exposed wire / electrical hazard":["खुला तार / विद्युत जोखिम","उघडी तार / विद्युत धोका"],"Public health centre facility issue":["जन स्वास्थ्य केंद्र सुविधा समस्या","सार्वजनिक आरोग्य केंद्र सुविधा समस्या"],"Unsafe public sanitation condition":["असुरक्षित सार्वजनिक स्वच्छता स्थिति","असुरक्षित सार्वजनिक स्वच्छता स्थिती"],"Delayed certificate / record service":["प्रमाणपत्र / अभिलेख सेवा में देरी","प्रमाणपत्र / अभिलेख सेवेत विलंब"],"Land record correction request":["भूमि अभिलेख सुधार अनुरोध","जमीन अभिलेख दुरुस्ती विनंती"],"Gram panchayat service issue":["ग्राम पंचायत सेवा समस्या","ग्रामपंचायत सेवा समस्या"],"Public park / public space maintenance":["सार्वजनिक उद्यान / स्थान का रखरखाव","सार्वजनिक उद्यान / जागेची देखभाल"],"Women safety / harassment concern":["महिला सुरक्षा / उत्पीड़न संबंधी समस्या","महिला सुरक्षा / छळ संबंधी समस्या"],"Child safety / protection concern":["बाल सुरक्षा / संरक्षण संबंधी समस्या","बाल सुरक्षा / संरक्षण संबंधी समस्या"],"Welfare scheme application delay":["कल्याण योजना आवेदन में देरी","कल्याण योजनेच्या अर्जात विलंब"],"Government school infrastructure issue":["सरकारी विद्यालय बुनियादी ढांचा समस्या","शासकीय शाळा पायाभूत सुविधा समस्या"],"Bus stop / public transport facility issue":["बस स्टॉप / सार्वजनिक परिवहन सुविधा समस्या","बस थांबा / सार्वजनिक वाहतूक सुविधा समस्या"],"Agricultural extension service request":["कृषि विस्तार सेवा अनुरोध","कृषी विस्तार सेवा विनंती"],"Irrigation support / canal maintenance":["सिंचाई सहायता / नहर रखरखाव","सिंचन सहाय्य / कालवा देखभाल"],"Veterinary service access issue":["पशु चिकित्सा सेवा तक पहुँच की समस्या","पशुवैद्यकीय सेवा मिळण्याची समस्या"],"Ration shop service grievance":["राशन दुकान सेवा शिकायत","रेशन दुकान सेवा तक्रार"],"Threat / immediate public safety concern":["खतरा / तत्काल जन सुरक्षा समस्या","धोका / तातडीची सार्वजनिक सुरक्षा समस्या"],"Localised flooding / storm damage":["स्थानीय बाढ़ / तूफान से क्षति","स्थानिक पूर / वादळामुळे नुकसान"],"Complaint routed to wrong department":["गलत विभाग में भेजी गई शिकायत","चुकीच्या विभागाकडे पाठवलेली तक्रार"],"Repeated unresolved civic issue":["बार-बार अनसुलझी नागरिक समस्या","वारंवार निराकरण न झालेली नागरी समस्या"],"Confidential medical-service access concern":["गोपनीय चिकित्सा सेवा प्राप्ति संबंधी समस्या","गोपनीय वैद्यकीय सेवा मिळण्याची समस्या"],"Agriculture Department":["कृषि विभाग","कृषी विभाग"],"Animal Husbandry Department":["पशुपालन विभाग","पशुसंवर्धन विभाग"],"Disaster Management Cell":["आपदा प्रबंधन प्रकोष्ठ","आपत्ती व्यवस्थापन कक्ष"],"District Child Protection Unit":["जिला बाल संरक्षण इकाई","जिल्हा बाल संरक्षण विभाग"],"District Grievance Coordination Cell":["जिला शिकायत समन्वय प्रकोष्ठ","जिल्हा तक्रार समन्वय कक्ष"],"District Women Support Cell":["जिला महिला सहायता प्रकोष्ठ","जिल्हा महिला सहाय्य कक्ष"],"Education Department":["शिक्षा विभाग","शिक्षण विभाग"],"Electricity Distribution Department":["विद्युत वितरण विभाग","वीज वितरण विभाग"],"Food and Civil Supplies Department":["खाद्य और नागरिक आपूर्ति विभाग","अन्न व नागरी पुरवठा विभाग"],"Municipal Administration":["नगर प्रशासन","नगर प्रशासन"],"Police / Public Safety Liaison":["पुलिस / जन सुरक्षा संपर्क","पोलीस / सार्वजनिक सुरक्षा संपर्क"],"Public Health Department":["जन स्वास्थ्य विभाग","सार्वजनिक आरोग्य विभाग"],"Public Works Department":["लोक निर्माण विभाग","सार्वजनिक बांधकाम विभाग"],"Revenue Department":["राजस्व विभाग","महसूल विभाग"],"Rural Development Department":["ग्रामीण विकास विभाग","ग्रामविकास विभाग"],"Sanitation Department":["स्वच्छता विभाग","स्वच्छता विभाग"],"Social Justice Department":["सामाजिक न्याय विभाग","सामाजिक न्याय विभाग"],"Transport Department":["परिवहन विभाग","परिवहन विभाग"],"Water Supply Department":["जल आपूर्ति विभाग","पाणीपुरवठा विभाग"],"Women and Child Development Department":["महिला और बाल विकास विभाग","महिला व बाल विकास विभाग"],"awaiting confirmation":["पुष्टि की प्रतीक्षा","पुष्टीची प्रतीक्षा"],"classification":["वर्गीकरण","वर्गीकरण"],"policy":["नीति","धोरण"],"retrieval":["साक्ष्य खोज","पुरावे शोध"],"verification":["सत्यापन","पडताळणी"],"risk":["जोखिम","धोका"],"recommendation":["सुझाव","सूचना"],"description":["विवरण","वर्णन"],"locality reference":["स्थान संदर्भ","ठिकाण संदर्भ"],"category candidate":["सुझाई गई श्रेणी","सुचवलेली श्रेणी"],"tracking reference":["ट्रैकिंग संदर्भ","मागोवा संदर्भ"],"version":["संस्करण","आवृत्ती"],"created":["बनाया गया","तयार केले"],"in progress":["प्रगति में","प्रगतीपथावर"],"completed":["पूरा","पूर्ण"],"submitted":["दर्ज","नोंदवले"],"triage":["प्राथमिक समीक्षा","प्राथमिक तपासणी"],"human review":["मानवीय समीक्षा","मानवी पुनरावलोकन"],"assignment pending":["आवंटन लंबित","वाटप प्रलंबित"],"assigned":["आवंटित","वाटप केले"],"awaiting clarification":["स्पष्टीकरण की प्रतीक्षा","स्पष्टीकरणाची प्रतीक्षा"],"resolution proposed":["समाधान प्रस्तावित","निराकरण प्रस्तावित"],"resolved":["समाधान हुआ","निराकरण झाले"],"closed":["बंद","बंद"],"disputed":["विवादित","वादग्रस्त"],"reopened":["फिर खोला गया","पुन्हा उघडले"],"enrichment pending":["विश्लेषण लंबित","विश्लेषण प्रलंबित"],"enrichment delayed":["विश्लेषण में देरी","विश्लेषणात विलंब"],"awaiting dependency":["निर्भरता की प्रतीक्षा","अवलंबित्वाची प्रतीक्षा"],"within sla":["समयसीमा के भीतर","मुदतीत"],"due soon":["समयसीमा निकट","मुदत जवळ"],"overdue":["समयसीमा पार","मुदत ओलांडली"],"unknown":["अज्ञात","अज्ञात"]});
Object.assign(catalog,{"Explore common issues and begin your grievance.":["सामान्य समस्याएँ देखें और अपनी शिकायत शुरू करें।","सामान्य समस्या पहा आणि तक्रार सुरू करा."],"Login unavailable":["साइन इन उपलब्ध नहीं है","साइन इन उपलब्ध नाही"],"Registration unavailable":["पंजीकरण उपलब्ध नहीं है","नोंदणी उपलब्ध नाही"],"Enrollment failed":["सक्रियण विफल हुआ","सक्रियकरण अयशस्वी"],"Request failed.":["अनुरोध विफल हुआ।","विनंती अयशस्वी."],"Request failed":["अनुरोध विफल हुआ","विनंती अयशस्वी"],"Sign-in unavailable. Try again later.":["साइन इन उपलब्ध नहीं है। बाद में प्रयास करें।","साइन इन उपलब्ध नाही. नंतर प्रयत्न करा."],"This record is unavailable.":["यह रिकॉर्ड उपलब्ध नहीं है।","ही नोंद उपलब्ध नाही."],"Check the required fields and try again.":["आवश्यक विवरण जांचें और पुनः प्रयास करें।","आवश्यक तपशील तपासा आणि पुन्हा प्रयत्न करा."],"Too many requests. Try again shortly.":["बहुत अधिक अनुरोध हैं। थोड़ी देर बाद प्रयास करें।","खूप विनंत्या झाल्या आहेत. थोड्या वेळाने पुन्हा प्रयत्न करा."],"Voice recognition is unavailable in this browser. Text entry is available.":["इस ब्राउज़र में आवाज़ पहचान उपलब्ध नहीं है। लिखकर दर्ज करें।","या ब्राउझरमध्ये आवाज ओळख उपलब्ध नाही. मजकूर लिहा."],"Optional voice entry. Review and edit the transcript before confirmation.":["वैकल्पिक आवाज़ प्रविष्टि। पुष्टि से पहले लिखे विवरण की समीक्षा करें।","ऐच्छिक आवाज नोंद. पुष्टीपूर्वी मजकूर तपासा व संपादित करा."],"on track":["समय पर","वेळेत"],"breached":["समयसीमा पार","मुदत ओलांडली"],"warning":["चेतावनी","इशारा"],"pending":["लंबित","प्रलंबित"],"published":["प्रकाशित","प्रकाशित"],"dead letter":["विफल घटना","अयशस्वी घटना"],"running":["चल रहा है","चालू"],"failed":["विफल","अयशस्वी"],"read":["पढ़ा गया","वाचले"],"revoked":["रद्द","रद्द"],"expired":["समाप्त","कालबाह्य"],"active":["सक्रिय","सक्रिय"],"recent activity":["हालिया सक्रियता","अलीकडील सक्रियता"],"recent error":["हालिया त्रुटि","अलीकडील त्रुटी"],"human review required":["मानवीय समीक्षा आवश्यक","मानवी पुनरावलोकन आवश्यक"],"clarification required":["स्पष्टीकरण आवश्यक","स्पष्टीकरण आवश्यक"],"manual review required":["मानवीय समीक्षा आवश्यक","मानवी पुनरावलोकन आवश्यक"]});
Object.assign(catalog,{"Every concern deserves to be heard.":["हर शिकायत सुनी जानी चाहिए।","प्रत्येक तक्रार ऐकली गेली पाहिजे."],"English, Hindi, Marathi, Gujarati and Telugu are available. Advanced staff labels may appear in English.":["अंग्रेज़ी, हिंदी, मराठी, गुजराती और तेलुगु उपलब्ध हैं। उन्नत कर्मचारी लेबल अंग्रेज़ी में हो सकते हैं।","इंग्रजी, हिंदी, मराठी, गुजराती आणि तेलुगू उपलब्ध आहेत. प्रगत कर्मचारी लेबल इंग्रजीत असू शकतात."]});
const regionalCatalog:Record<string,[string,string]>={"every concern deserves to be heard.":["દરેક ફરિયાદ સાંભળવી જરૂરી છે.","ప్రతి సమస్యను వినాలి."],"public grievance redressal system":["જાહેર ફરિયાદ નિવારણ પ્રણાલી","ప్రజా ఫిర్యాదుల పరిష్కార వ్యవస్థ"],"public grievance and citizen services":["જાહેર ફરિયાદ અને નાગરિક સેવાઓ","ప్రజా ఫిర్యాదులు మరియు పౌర సేవలు"],"public grievance services":["જાહેર ફરિયાદ સેવાઓ","ప్రజా ఫిర్యాదు సేవలు"],"home":["મુખ્ય પાનું","ముఖపుట"],"features":["સુવિધાઓ","సదుపాయాలు"],"how it works":["કેવી રીતે કામ કરે છે","ఎలా పనిచేస్తుంది"],"about":["અમારા વિશે","మా గురించి"],"faq":["સામાન્ય પ્રશ્નો","తరచుగా అడిగే ప్రశ్నలు"],"contact":["સંપર્ક","సంప్రదించండి"],"language":["ભાષા","భాష"],"sign in":["સાઇન ઇન","ప్రవేశించండి"],"register":["નોંધણી","నమోదు"],"sign out":["સાઇન આઉટ","నిష్క్రమించండి"],"my workspace":["મારું કાર્યક્ષેત્ર","నా కార్యస్థలం"],"help & faq":["મદદ અને સામાન્ય પ્રશ્નો","సహాయం మరియు ప్రశ్నలు"],"skip to content":["મુખ્ય સામગ્રી પર જાઓ","ప్రధాన విషయానికి వెళ్లండి"],"accessible services · transparent resolution":["સુલભ સેવાઓ · પારદર્શક નિવારણ","అందుబాటు సేవలు · పారదర్శక పరిష్కారం"],"your concerns. our shared responsibility.":["તમારી સમસ્યાઓ. આપણી સહિયારી જવાબદારી.","మీ సమస్యలు. మన ఉమ్మడి బాధ్యత."],"submit a civic grievance, receive assistance in your preferred language and follow its progress from registration to resolution.":["નાગરિક ફરિયાદ નોંધાવો, પસંદગીની ભાષામાં મદદ મેળવો અને નિવારણ સુધી પ્રગતિ જુઓ.","పౌర ఫిర్యాదును నమోదు చేయండి, మీ భాషలో సహాయం పొందండి, పరిష్కారం వరకు పురోగతిని చూడండి."],"register a grievance":["ફરિયાદ નોંધાવો","ఫిర్యాదు నమోదు చేయండి"],"track a grievance":["ફરિયાદની સ્થિતિ જુઓ","ఫిర్యాదు స్థితిని చూడండి"],"quick services":["ઝડપી સેવાઓ","త్వరిత సేవలు"],"describe your concern and confirm your application.":["તમારી સમસ્યા જણાવો અને અરજીની પુષ્ટિ કરો.","మీ సమస్యను వివరించి దరఖాస్తును నిర్ధారించండి."],"view the status of a submitted grievance.":["નોંધાવેલી ફરિયાદની સ્થિતિ જુઓ.","నమోదైన ఫిర్యాదు స్థితిని చూడండి."],"find answers and guidance for using the portal.":["પોર્ટલના ઉપયોગ માટે માર્ગદર્શન મેળવો.","పోర్టల్ వాడటానికి మార్గదర్శనం పొందండి."],"common civic concerns":["સામાન્ય નાગરિક સમસ્યાઓ","సాధారణ పౌర సమస్యలు"],"explore common issues and begin your grievance.":["સામાન્ય સમસ્યાઓ જુઓ અને ફરિયાદ શરૂ કરો.","సాధారణ సమస్యలను చూసి ఫిర్యాదు ప్రారంభించండి."],"roads and public infrastructure":["રસ્તા અને જાહેર માળખું","రోడ్లు మరియు ప్రజా మౌలిక సదుపాయాలు"],"water supply":["પાણી પુરવઠો","నీటి సరఫరా"],"sanitation and waste":["સ્વચ્છતા અને કચરો","పారిశుధ్యం మరియు చెత్త"],"street lighting":["શેરીની લાઇટ","వీధి దీపాలు"],"public service delivery":["જાહેર સેવાઓ","ప్రజా సేవలు"],"other civic issues":["અન્ય નાગરિક સમસ્યાઓ","ఇతర పౌర సమస్యలు"],"report an issue →":["સમસ્યા નોંધાવો →","సమస్యను నమోదు చేయండి →"],"four simple steps to register and follow your grievance.":["ફરિયાદ નોંધાવવા અને તેની પ્રગતિ જોવા ચાર સરળ પગલાં.","ఫిర్యాదు నమోదు మరియు పురోగతి చూడటానికి నాలుగు సులభ దశలు."],"describe the issue":["સમસ્યા જણાવો","సమస్యను వివరించండి"],"choose a service category and provide a locality and clear description.":["સેવાની શ્રેણી પસંદ કરો અને સ્થળ તથા વર્ણન લખો.","సేవా వర్గాన్ని ఎంచుకొని ప్రాంతం, వివరాలు ఇవ్వండి."],"review and submit":["ચકાસો અને મોકલો","పరిశీలించి సమర్పించండి"],"check your draft and explicitly confirm the complaint.":["મસૂદો તપાસીને ફરિયાદની પુષ્ટિ કરો.","ముసాయిదాను తనిఖీ చేసి ఫిర్యాదును నిర్ధారించండి."],"track progress":["પ્રગતિ જુઓ","పురోగతిని చూడండి"],"keep your registration reference and view updates in your account.":["નોંધણી નંબર સાચવો અને તમારા ખાતામાં સ્થિતિ જુઓ.","నమోదు సంఖ్యను ఉంచుకొని ఖాతాలో తాజా స్థితిని చూడండి."],"review the outcome":["પરિણામ તપાસો","ఫలితాన్ని పరిశీలించండి"],"accept a resolution or raise a dispute if the problem remains.":["નિવારણ સ્વીકારો અથવા સમસ્યા બાકી હોય તો વાંધો નોંધાવો.","పరిష్కారాన్ని అంగీకరించండి లేదా సమస్య ఉంటే అభ్యంతరం నమోదు చేయండి."],"intelligent assistance":["બુદ્ધિશાળી સહાય","తెలివైన సహాయం"],"support at every step":["દરેક પગલે સહાય","ప్రతి దశలో సహాయం"],"get category suggestions, clear status updates and coordinated review. authorized staff remain responsible for decisions.":["શ્રેણી સૂચનો, સ્થિતિ અને સમન્વિત સમીક્ષા મેળવો. નિર્ણયો માટે અધિકૃત કર્મચારીઓ જવાબદાર છે.","వర్గ సూచనలు, స్పష్టమైన స్థితి, సమన్వయ సమీక్ష పొందండి. నిర్ణయాలకు అధికార సిబ్బంది బాధ్యత వహిస్తారు."],"explore all features →":["બધી સુવિધાઓ જુઓ →","అన్ని సదుపాయాలు చూడండి →"],"staff access":["કર્મચારી પ્રવેશ","సిబ్బంది ప్రవేశం"],"separate workspaces for authorized grievance officers, departments and administrators.":["અધિકૃત ફરિયાદ અધિકારીઓ, વિભાગો અને સંચાલકો માટે અલગ કાર્યક્ષેત્ર.","అధికార ఫిర్యాదు అధికారులు, శాఖలు, నిర్వాహకులకు వేర్వేరు కార్యస్థలాలు."],"grievance officer":["ફરિયાદ અધિકારી","ఫిర్యాదు అధికారి"],"department officer":["વિભાગીય અધિકારી","శాఖ అధికారి"],"administrator":["સંચાલક","నిర్వాహకుడు"],"department":["વિભાગ","శాఖ"],"citizen":["નાગરિક","పౌరుడు"],"independent student-developed hackfusion project":["વિદ્યાર્થીઓ દ્વારા વિકસિત સ્વતંત્ર HackFusion પ્રોજેક્ટ","విద్యార్థులు రూపొందించిన స్వతంత్ర HackFusion ప్రాజెక్టు"],"use demonstration data only. for actual grievances, use the official public grievance service.":["માત્ર પ્રદર્શન માહિતી વાપરો. વાસ્તવિક ફરિયાદ માટે સત્તાવાર સેવા વાપરો.","ప్రదర్శన సమాచారం మాత్రమే వాడండి. నిజమైన ఫిర్యాదులకు అధికారిక సేవను వాడండి."],"official grievance portal":["સત્તાવાર ફરિયાદ પોર્ટલ","అధికారిక ఫిర్యాదు పోర్టల్"],"privacy and safe use":["ગોપનીયતા અને સુરક્ષિત ઉપયોગ","గోప్యత మరియు సురక్షిత వినియోగం"],"citizen portal":["નાગરિક પોર્ટલ","పౌర పోర్టల్"],"officer workspace":["અધિકારી કાર્યક્ષેત્ર","అధికారి కార్యస్థలం"],"department coordination":["વિભાગીય સમન્વય","శాఖల సమన్వయం"],"district analytics":["જિલ્લા વિશ્લેષણ","జిల్లా విశ్లేషణ"],"start complaint":["ફરિયાદ શરૂ કરો","ఫిర్యాదు ప్రారంభించండి"],"description":["વર્ણન","వివరణ"],"locality":["સ્થળ","ప్రాంతం"],"category":["શ્રેણી","వర్గం"],"save draft":["મસૂદો સાચવો","ముసాయిదాను సేవ్ చేయండి"],"confirm registration":["નોંધણીની પુષ્ટિ કરો","నమోదును నిర్ధారించండి"],"my grievances":["મારી ફરિયાદો","నా ఫిర్యాదులు"],"profile name":["તમારું નામ","మీ పేరు"],"save profile":["પ્રોફાઇલ સાચવો","ప్రొఫైల్ సేవ్ చేయండి"],"select category":["શ્રેણી પસંદ કરો","వర్గాన్ని ఎంచుకోండి"],"review the saved draft":["સાચવેલો મસૂદો તપાસો","సేవ్ చేసిన ముసాయిదాను పరిశీలించండి"],"i confirm these details":["હું આ વિગતોની પુષ્ટિ કરું છું","ఈ వివరాలను నిర్ధారిస్తున్నాను"],"tracking reference":["ફરિયાદ નંબર","ఫిర్యాదు సంఖ్య"],"find grievance":["ફરિયાદ શોધો","ఫిర్యాదును వెతకండి"],"workspace menu":["કાર્યક્ષેત્ર મેનૂ","కార్యస్థల మెనూ"],"overview":["ઝલક","అవలోకనం"],"tracking":["સ્થિતિ","స్థితి"],"profile":["પ્રોફાઇલ","ప్రొఫైల్"],"notifications":["સૂચનાઓ","సూచనలు"],"queue":["ફરિયાદોની યાદી","ఫిర్యాదుల జాబితా"],"intelligence":["વિશ્લેષણ","విశ్లేషణ"],"reviews":["સમીક્ષા","సమీక్షలు"],"lifecycle":["ફરિયાદની પ્રગતિ","ఫిర్యాదు పురోగతి"],"execution":["કાર્યवाही","కార్యాచరణ"],"coordination":["સમન્વય","సమన్వయం"],"operations":["સંચાલન","కార్యకలాపాలు"],"invitations":["આમંત્રણ","ఆహ్వానాలు"],"analytics":["વિશ્લેષણ","విశ్లేషణ"],"simulation":["અનુકરણ","అనుకరణ"],"recovery":["પુનઃપ્રાપ્તિ","పునరుద్ధరణ"],"complete the details below. review your draft before submitting your grievance.":["નીચે વિગતો ભરો. ફરિયાદ મોકલતા પહેલાં મસૂદો તપાસો.","కింది వివరాలు నింపండి. ఫిర్యాదు సమర్పించే ముందు ముసాయిదాను పరిశీలించండి."],"describe issue":["સમસ્યા જણાવો","సమస్యను వివరించండి"],"review details":["વિગતો તપાસો","వివరాలను పరిశీలించండి"],"registration complete":["નોંધણી પૂર્ણ","నమోదు పూర్తయింది"],"need help choosing a category?":["શ્રેણી પસંદ કરવામાં મદદ જોઈએ છે?","వర్గాన్ని ఎంచుకోవడంలో సహాయం కావాలా?"],"enter your complaint above and get a suggested service category. you can always choose a category yourself.":["ઉપર ફરિયાદ લખો અને શ્રેણીનું સૂચન મેળવો. તમે જાતે પણ શ્રેણી પસંદ કરી શકો છો.","పైన ఫిర్యాదు రాసి వర్గ సూచన పొందండి. మీరే వర్గాన్ని ఎంచుకోవచ్చు."],"suggest category":["શ્રેણી સૂચવો","వర్గాన్ని సూచించండి"],"no confident match. choose a category manually.":["યોગ્ય મેળ મળ્યો નથી. જાતે શ્રેણી પસંદ કરો.","సరైన సరిపోలిక లేదు. వర్గాన్ని మీరే ఎంచుకోండి."],"check the selected category before saving.":["સાચવતા પહેલાં પસંદ કરેલી શ્રેણી તપાસો.","సేవ్ చేసే ముందు ఎంచుకున్న వర్గాన్ని తనిఖీ చేయండి."],"speak your complaint":["ફરિયાદ બોલો","ఫిర్యాదును మాట్లాడండి"],"stop recording":["રેકોર્ડિંગ બંધ કરો","రికార్డింగ్ ఆపండి"],"voice recognition is unavailable in this browser. text entry is available.":["આ બ્રાઉઝરમાં અવાજ ઓળખ ઉપલબ્ધ નથી. લખી શકો છો.","ఈ బ్రౌజర్‌లో వాయిస్ గుర్తింపు లేదు. టైప్ చేయవచ్చు."],"optional voice entry. review and edit the transcript before confirmation.":["અવાજથી લખવું વૈકલ્પિક છે. પુષ્ટિ પહેલાં લખાણ તપાસો.","వాయిస్ నమోదు ఐచ్ఛికం. నిర్ధారణ ముందు వచనాన్ని పరిశీలించండి."],"loading…":["લોડ થઈ રહ્યું છે…","లోడ్ అవుతోంది…"],"action completed successfully.":["કાર્ય સફળ થયું.","చర్య విజయవంతమైంది."],"missing fields":["બાકી વિગતો","మిగిలిన వివరాలు"],"grievance registered":["ફરિયાદ નોંધાઈ","ఫిర్యాదు నమోదైంది"],"your complaint has been submitted. keep the tracking reference for future updates.":["તમારી ફરિયાદ નોંધાઈ છે. ફરિયાદ નંબર સાચવો.","మీ ఫిర్యాదు నమోదైంది. తదుపరి సమాచారం కోసం ఫిర్యాదు సంఖ్యను ఉంచుకోండి."],"track your complaint":["ફરિયાદની સ્થિતિ જુઓ","ఫిర్యాదు స్థితిని చూడండి"],"new draft":["નવો મસૂદો","కొత్త ముసాయిదా"],"previous page":["પાછલું પાનું","మునుపటి పేజీ"],"next page":["આગલું પાનું","తదుపరి పేజీ"],"view resolution / clarification":["નિવારણ / સ્પષ્ટતા જુઓ","పరిష్కారం / వివరణ చూడండి"],"view agent progress":["સહાયની પ્રગતિ જુઓ","సహాయక పురోగతి చూడండి"],"load timeline":["સમયરેખા જુઓ","కాలక్రమాన్ని చూడండి"],"due":["નિયત તારીખ","గడువు"],"search loaded records":["નોંધો શોધો","రికార్డులను వెతకండి"],"sign in to jansahayak":["જનસહાયકમાં સાઇન ઇન કરો","జనసహాయక్‌లో ప్రవేశించండి"],"sign in to access your authorized services.":["અધિકૃત સેવાઓ માટે સાઇન ઇન કરો.","మీకు అనుమతి ఉన్న సేవలకు ప్రవేశించండి."],"sign in with identity provider":["સુરક્ષિત સાઇન ઇન","సురక్షిత ప్రవేశం"],"choose your portal":["તમારું પોર્ટલ પસંદ કરો","మీ పోర్టల్ ఎంచుకోండి"],"register as":["તરીકે નોંધણી કરો","గా నమోదు చేయండి"],"sign in as":["તરીકે સાઇન ઇન કરો","గా ప్రవేశించండి"],"cancel":["રદ કરો","రద్దు చేయండి"],"activate invited staff account":["આમંત્રિત કર્મચારી ખાતું સક્રિય કરો","ఆహ్వానిత సిబ్బంది ఖాతాను సక్రియం చేయండి"],"display name":["નામ","పేరు"],"staff invitation code":["કર્મચારી આમંત્રણ કોડ","సిబ్బంది ఆహ్వాన కోడ్"],"activate staff account":["કર્મચારી ખાતું સક્રિય કરો","సిబ్బంది ఖాతాను సక్రియం చేయండి"],"track your grievance":["તમારી ફરિયાદની સ્થિતિ જુઓ","మీ ఫిర్యాదు స్థితిని చూడండి"],"keep your registration reference ready":["ફરિયાદ નંબર તૈયાર રાખો","ఫిర్యాదు సంఖ్యను సిద్ధంగా ఉంచండి"],"sign in / open workspace":["સાઇન ઇન / કાર્યક્ષેત્ર ખોલો","ప్రవేశించండి / కార్యస్థలం తెరవండి"],"frequently asked questions":["સામાન્ય પ્રશ્નો","తరచుగా అడిగే ప్రశ్నలు"],"platform features":["પોર્ટલની સુવિધાઓ","పోర్టల్ సదుపాయాలు"],"about jansahayak ai":["જનસહાયક AI વિશે","జనసహాయక్ AI గురించి"],"contact and support":["સંપર્ક અને સહાય","సంప్రదింపు మరియు సహాయం"],"open workspace":["કાર્યક્ષેત્ર ખોલો","కార్యస్థలం తెరవండి"],"get started":["શરૂ કરો","ప్రారంభించండి"],"submitted":["નોંધાયેલ","నమోదైంది"],"closed":["બંધ","ముగిసింది"],"resolved":["નિવારણ થયું","పరిష్కరించబడింది"],"in progress":["પ્રગતિમાં","ప్రగతిలో"],"pending":["બાકી","పెండింగ్"],"assigned":["સોંપેલ","కేటాయించబడింది"],"triage":["પ્રાથમિક સમીક્ષા","ప్రాథమిక సమీక్ష"],"human review":["માનવીય સમીક્ષા","మానవ సమీక్ష"],"awaiting clarification":["સ્પષ્ટતાની રાહ","వివరణ కోసం వేచి ఉంది"],"awaiting confirmation":["પુષ્ટિની રાહ","నిర్ధారణ కోసం వేచి ఉంది"],"assignment pending":["સોંપણી બાકી","కేటాయింపు పెండింగ్"],"resolution proposed":["નિવારણ સૂચવ્યું","పరిష్కారం ప్రతిపాదించబడింది"],"disputed":["વાંધો નોંધાયો","అభ్యంతరం నమోదైంది"],"reopened":["ફરી ખોલ્યું","మళ్లీ తెరవబడింది"],"completed":["પૂર્ણ","పూర్తయింది"],"potholes / damaged roads":["ખાડા / ખરાબ રસ્તા","గుంతలు / దెబ్బతిన్న రోడ్లు"],"footpath / sidewalk damage":["ફૂટપાથનું નુકસાન","పాదచారి మార్గం నష్టం"],"pipeline leakage":["પાઇપલાઇન લીકેજ","పైప్‌లైన్ లీకేజీ"],"irregular water supply":["અનિયમિત પાણી પુરવઠો","అక్రమ నీటి సరఫరా"],"water quality concern":["પાણીની ગુણવત્તાની સમસ્યા","నీటి నాణ్యత సమస్య"],"missed waste collection":["કચરો ઉઠાવવામાં આવ્યો નથી","చెత్త సేకరించలేదు"],"open dumping / litter":["ખુલ્લામાં કચરો","బహిరంగ చెత్త"],"blocked drainage":["બંધ ગટર","మూసుకుపోయిన కాలువ"],"streetlight not working":["શેરીની લાઇટ બંધ","వీధి దీపం పనిచేయడం లేదు"],"exposed wire / electrical hazard":["ખુલ્લો વાયર / વીજ જોખમ","బయటపడిన తీగ / విద్యుత్ ప్రమాదం"],"public health centre facility issue":["જાહેર આરોગ્ય કેન્દ્રની સમસ્યા","ప్రజా ఆరోగ్య కేంద్ర సదుపాయ సమస్య"],"unsafe public sanitation condition":["અસુરક્ષિત જાહેર સ્વચ્છતા","అసురక్షిత పారిశుధ్య పరిస్థితి"],"delayed certificate / record service":["પ્રમાણપત્ર / દસ્તાવેજમાં વિલંબ","ధ్రువపత్రం / రికార్డు ఆలస్యం"],"land record correction request":["જમીન રેકોર્ડ સુધારાની વિનંતી","భూ రికార్డు సవరణ అభ్యర్థన"],"gram panchayat service issue":["ગ્રામ પંચાયત સેવા સમસ્યા","గ్రామ పంచాయతీ సేవా సమస్య"],"public park / public space maintenance":["જાહેર બગીચાની જાળવણી","ప్రజా పార్కు నిర్వహణ"],"women safety / harassment concern":["મહિલા સુરક્ષા / સતામણી","మహిళల భద్రత / వేధింపులు"],"child safety / protection concern":["બાળ સુરક્ષા / સંરક્ષણ","పిల్లల భద్రత / రక్షణ"],"welfare scheme application delay":["કલ્યાણ યોજના અરજીમાં વિલંબ","సంక్షేమ పథకం దరఖాస్తు ఆలస్యం"],"government school infrastructure issue":["સરકારી શાળાની સુવિધા સમસ્યા","ప్రభుత్వ పాఠశాల మౌలిక సదుపాయ సమస్య"],"bus stop / public transport facility issue":["બસ સ્ટોપ / જાહેર પરિવહન સમસ્યા","బస్ స్టాప్ / ప్రజా రవాణా సమస్య"],"agricultural extension service request":["કૃષિ સેવા વિનંતી","వ్యవసాయ విస్తరణ సేవ అభ్యర్థన"],"irrigation support / canal maintenance":["સિંચાઈ / નહેર જાળવણી","నీటిపారుదల / కాలువ నిర్వహణ"],"veterinary service access issue":["પશુચિકિત્સા સેવા સમસ્યા","పశువైద్య సేవ అందుబాటు సమస్య"],"ration shop service grievance":["રેશન દુકાનની ફરિયાદ","రేషన్ దుకాణం ఫిర్యాదు"],"threat / immediate public safety concern":["તાત્કાલિક જાહેર સુરક્ષા જોખમ","తక్షణ ప్రజా భద్రత సమస్య"],"localised flooding / storm damage":["સ્થાનિક પૂર / વાવાઝોડાનું નુકસાન","స్థానిక వరద / తుఫాను నష్టం"],"complaint routed to wrong department":["ખોટા વિભાગમાં ફરિયાદ","తప్పు శాఖకు పంపిన ఫిర్యాదు"],"repeated unresolved civic issue":["વારંવાર વણઉકેલાયેલી સમસ્યા","పదేపదే పరిష్కారం కాని సమస్య"],"confidential medical-service access concern":["ગોપનીય તબીબી સેવા સમસ્યા","గోప్య వైద్య సేవ అందుబాటు సమస్య"],"english, hindi, marathi, gujarati and telugu are available. advanced staff labels may appear in english.":["અંગ્રેજી, હિન્દી, મરાઠી, ગુજરાતી અને તેલુગુ ઉપલબ્ધ છે. અદ્યતન કર્મચારી લેબલ અંગ્રેજીમાં હોઈ શકે છે.","ఇంగ్లీష్, హిందీ, మరాఠీ, గుజరాతీ, తెలుగు అందుబాటులో ఉన్నాయి. అధునాతన సిబ్బంది లేబుళ్లు ఇంగ్లీష్‌లో ఉండవచ్చు."]};
Object.assign(regionalCatalog,{"ai command center":["એઆઈ સંચાલન કેન્દ્ર","ఏఐ నియంత్రణ కేంద్రం"],"accept and close":["સ્વીકારો અને બંધ કરો","అంగీకరించి ముగించండి"],"accept support request":["સહાય વિનંતી સ્વીકારો","సహాయ అభ్యర్థనను అంగీకరించండి"],"access denied or service unavailable":["પ્રવેશ નકારાયો અથવા સેવા ઉપલબ્ધ નથી","ప్రవేశం నిరాకరించబడింది లేదా సేవ అందుబాటులో లేదు"],"access token":["પ્રવેશ ટોકન","ప్రవేశ టోకెన్"],"acknowledge my assignment":["મારી સોંપણી સ્વીકારો","నా కేటాయింపును ధృవీకరించండి"],"action":["કાર્યवाही","చర్య"],"actual government grievances":["વાસ્તવિક સરકારી ફરિયાદો","నిజమైన ప్రభుత్వ ఫిర్యాదులు"],"add evidence":["પુરાવો ઉમેરો","ఆధారం జోడించండి"],"advisory only. human authorization is required for execution.":["માત્ર સલાહ. કાર્યવાહી માટે માનવીય મંજૂરી જરૂરી છે.","సలహా మాత్రమే. అమలుకు మానవ అనుమతి అవసరం."],"advisory processing failed. use retry or manual review.":["સલાહ પ્રક્રિયા નિષ્ફળ. ફરી પ્રયત્ન કરો અથવા માનવીય સમીક્ષા કરો.","సలహా ప్రక్రియ విఫలమైంది. మళ్లీ ప్రయత్నించండి లేదా మానవ సమీక్ష చేయండి."],"advisory recommendations":["સલાહરૂપ સૂચનો","సలహా సూచనలు"],"agent processing and case progress":["એજન્ટ પ્રક્રિયા અને ફરિયાદની પ્રગતિ","ఏజెంట్ ప్రక్రియ మరియు ఫిర్యాదు పురోగతి"],"agentic ai intelligence":["એજન્ટિક એઆઈ વિશ્લેષણ","ఏజెంటిక్ ఏఐ విశ్లేషణ"],"agentic ai workspace":["એજન્ટિક એઆઈ કાર્યક્ષેત્ર","ఏజెంటిక్ ఏఐ కార్యస్థలం"],"aggregate knowledge graph":["સંયુક્ત જ્ઞાન આલેખ","సమగ్ర జ్ఞాన గ్రాఫ్"],"all departments (demo access)":["બધા વિભાગો (પ્રદર્શન પ્રવેશ)","అన్ని శాఖలు (ప్రదర్శన ప్రవేశం)"],"all nodes":["બધા નોડ","అన్ని నోడ్‌లు"],"all statuses":["બધી સ્થિતિઓ","అన్ని స్థితులు"],"analysis period":["વિશ્લેષણ સમયગાળો","విశ్లేషణ కాలం"],"anomaly candidates":["સંભવિત અસામાન્યતા","సంభావ్య అసాధారణతలు"],"apply search and filters":["શોધ અને ફિલ્ટર લાગુ કરો","శోధన, వడపోత వర్తింపజేయండి"],"approve resolution":["નિવારણ મંજૂર કરો","పరిష్కారాన్ని ఆమోదించండి"],"assigned officer":["નિયુક્ત અધિકારી","కేటాయించిన అధికారి"],"assignment":["સોંપણી","కేటాయింపు"],"assignment reason":["સોંપણીનું કારણ","కేటాయింపు కారణం"],"attempts":["પ્રયત્નો","ప్రయత్నాలు"],"audit activity":["ઓડિટ પ્રવૃત્તિ","ఆడిట్ కార్యకలాపాలు"],"awaiting response":["જવાબની રાહ","సమాధానం కోసం వేచి ఉంది"],"blocked by dependencies":["અવલંબનથી અટકેલું","ఆధారిత పనుల వల్ల నిలిచింది"],"budget":["અંદાજપત્ર","బడ్జెట్"],"cancel support request":["સહાય વિનંતી રદ કરો","సహాయ అభ్యర్థన రద్దు చేయండి"],"cancel support request?":["સહાય વિનંતી રદ કરવી?","సహాయ అభ్యర్థన రద్దు చేయాలా?"],"candidates are suggestions, not confirmed duplicates.":["આ માત્ર સૂચનો છે, પુષ્ટિ થયેલી નકલો નથી.","ఇవి సూచనలు మాత్రమే, నిర్ధారిత నకళ్లు కావు."],"case summary":["ફરિયાદનો સાર","ఫిర్యాదు సారాంశం"],"categories unavailable. retry loading categories before submitting.":["શ્રેણીઓ ઉપલબ્ધ નથી. મોકલતા પહેલાં ફરી લોડ કરો.","వర్గాలు అందుబాటులో లేవు. సమర్పించే ముందు మళ్లీ లోడ్ చేయండి."],"category agreement":["શ્રેણી મેળ","వర్గ సరిపోలిక"],"choose a task to get started. your access is determined by your account permissions.":["શરૂ કરવા કાર્ય પસંદ કરો. ખાતાની પરવાનગી મુજબ પ્રવેશ મળશે.","ప్రారంభించడానికి పని ఎంచుకోండి. ఖాతా అనుమతుల మేరకు ప్రవేశం ఉంటుంది."],"choose department":["વિભાગ પસંદ કરો","శాఖను ఎంచుకోండి"],"choose eligible officer":["પાત્ર અધિકારી પસંદ કરો","అర్హ అధికారి ఎంచుకోండి"],"choose grievance":["ફરિયાદ પસંદ કરો","ఫిర్యాదు ఎంచుకోండి"],"choose sign-in portal":["પ્રવેશ પોર્ટલ પસંદ કરો","ప్రవేశ పోర్టల్ ఎంచుకోండి"],"clarification history":["સ્પષ્ટતા ઇતિહાસ","వివరణ చరిత్ర"],"complete all work orders before proposing a resolution.":["નિવારણ સૂચવતા પહેલાં બધા કાર્ય આદેશ પૂર્ણ કરો.","పరిష్కారం ప్రతిపాదించే ముందు అన్ని పని ఆదేశాలు పూర్తి చేయండి."],"complete work":["કાર્ય પૂર્ણ કરો","పని పూర్తి చేయండి"],"completed intervals":["પૂર્ણ સમયગાળા","పూర్తయిన కాలవ్యవధులు"],"completed work order (optional)":["પૂર્ણ કાર્ય આદેશ (વૈકલ્પિક)","పూర్తయిన పని ఆదేశం (ఐచ్ఛికం)"],"completed work orders":["પૂર્ણ કાર્ય આદેશો","పూర్తయిన పని ఆదేశాలు"],"confirm assignment":["સોંપણીની પુષ્ટિ કરો","కేటాయింపును నిర్ధారించండి"],"confirm assignment or coordination action?":["સોંપણી કે સમન્વયની પુષ્ટિ કરવી?","కేటాయింపు లేదా సమన్వయ చర్యను నిర్ధారించాలా?"],"confirm supporting department":["સહાયક વિભાગની પુષ્ટિ કરો","సహాయక శాఖను నిర్ధారించండి"],"connect":["જોડો","అనుసంధానించండి"],"copy invitation":["આમંત્રણ નકલ કરો","ఆహ్వానాన్ని కాపీ చేయండి"],"count":["સંખ્યા","సంఖ్య"],"create supporting work order":["સહાયક કાર્ય આદેશ બનાવો","సహాయక పని ఆదేశం సృష్టించండి"],"create work order":["કાર્ય આદેશ બનાવો","పని ఆదేశం సృష్టించండి"],"cross-department support":["આંતરવિભાગીય સહાય","అంతర్ శాఖ సహాయం"],"daily capacity":["દૈનિક ક્ષમતા","రోజువారీ సామర్థ్యం"],"data limitations":["માહિતીની મર્યાદાઓ","డేటా పరిమితులు"],"date":["તારીખ","తేదీ"],"decision reason":["નિર્ણયનું કારણ","నిర్ణయ కారణం"],"department coordination and officer assignment":["વિભાગીય સમન્વય અને અધિકારી સોંપણી","శాఖ సమన్వయం మరియు అధికారి కేటాయింపు"],"department execution":["વિભાગીય કાર્યવાહી","శాఖ కార్యాచరణ"],"department scope":["વિભાગીય અધિકારક્ષેત્ર","శాఖ పరిధి"],"department workload":["વિભાગીય કાર્યભાર","శాఖ పనిభారం"],"designate officer":["અધિકારી નિયુક્ત કરો","అధికారిని నియమించండి"],"dispute resolution":["નિવારણ સામે વાંધો","పరిష్కారంపై అభ్యంతరం"],"effective":["અમલમાં","అమలులో"],"escalate overdue dependency":["મુદત વીતેલી નિર્ભરતા ઉપર મોકલો","గడువు మించిన ఆధారిత పనిని ఉన్నత స్థాయికి పంపండి"],"escalation requires an overdue incomplete prerequisite and does not unblock execution.":["મુદત વીતેલું અધૂરું પૂર્વકાર્ય જરૂરી છે; ઉચ્ચ સ્તરે મોકલવાથી કાર્ય ખુલતું નથી.","గడువు మించిన అసంపూర్ణ ముందస్తు పని అవసరం; ఎస్కలేషన్ అమలును తెరవదు."],"evidence hash":["પુરાવાની હેશ","ఆధార హ్యాష్"],"evidence observation":["પુરાવાનું અવલોકન","ఆధార పరిశీలన"],"execute approved assignment?":["મંજૂર સોંપણી અમલમાં મૂકવી?","ఆమోదిత కేటాయింపును అమలు చేయాలా?"],"expires":["સમાપ્તિ","గడువు ముగింపు"],"expires in hours":["કેટલા કલાકમાં સમાપ્ત","ఎన్ని గంటల్లో గడువు ముగుస్తుంది"],"external ai · synthetic data only":["બાહ્ય એઆઈ · માત્ર કૃત્રિમ માહિતી","బాహ్య ఏఐ · కృత్రిమ డేటా మాత్రమే"],"failed event recovery":["નિષ્ફળ ઘટનાની પુનઃપ્રાપ્તિ","విఫల ఘటన పునరుద్ధరణ"],"filter graph":["આલેખ ફિલ્ટર કરો","గ్రాఫ్ వడపోత"],"filter status":["સ્થિતિ ફિલ્ટર કરો","స్థితి వడపోత"],"forecast":["અનુમાન","అంచనా"],"generate invitation":["આમંત્રણ બનાવો","ఆహ్వానం సృష్టించండి"],"generated invitation code":["બનાવેલો આમંત્રણ કોડ","సృష్టించిన ఆహ్వాన కోడ్"],"generating…":["બનાવી રહ્યું છે…","సృష్టిస్తోంది…"],"get recommendation":["સૂચન મેળવો","సూచన పొందండి"],"graph relationships":["આલેખ સંબંધો","గ్రాఫ్ సంబంధాలు"],"grievance lifecycle":["ફરિયાદની જીવનચક્ર પ્રગતિ","ఫిర్యాదు జీవితచక్రం"],"grievance queues":["ફરિયાદોની કતાર","ఫిర్యాదుల వరుసలు"],"hide code":["કોડ છુપાવો","కోడ్ దాచండి"],"historical evidence":["ઐતિહાસિક પુરાવા","చారిత్రక ఆధారాలు"],"historical retrieval and execution details are suppressed for protected cases.":["સંરક્ષિત ફરિયાદોમાં ઐતિહાસિક શોધ અને અમલની વિગતો છુપાવાય છે.","రక్షిత కేసుల్లో చారిత్రక శోధన, అమలు వివరాలు దాచబడతాయి."],"historical synthetic evidence only. decisions do not authorize execution.":["માત્ર કૃત્રિમ ઐતિહાસિક પુરાવા. નિર્ણય અમલની મંજૂરી નથી.","కృత్రిమ చారిత్రక ఆధారాలు మాత్రమే. నిర్ణయాలు అమలుకు అనుమతి ఇవ్వవు."],"historical unresolved workload":["ઐતિહાસિક બાકી કાર્યભાર","చారిత్రక పెండింగ్ పనిభారం"],"hotspot groups":["સમસ્યા કેન્દ્રોના સમૂહ","సమస్య ప్రాంతాల సమూహాలు"],"hotspots":["સમસ્યા કેન્દ્રો","సమస్య ప్రాంతాలు"],"human authorization required before execution":["અમલ પહેલાં માનવીય મંજૂરી જરૂરી","అమలు ముందు మానవ అనుమతి అవసరం"],"human review queue":["માનવીય સમીક્ષા કતાર","మానవ సమీక్ష వరుస"],"i agree to send the selected synthetic example to gemini.":["પસંદ કરેલું કૃત્રિમ ઉદાહરણ Gemini ને મોકલવા સંમત છું.","ఎంచుకున్న కృత్రిమ ఉదాహరణను Geminiకి పంపడానికి అంగీకరిస్తున్నాను."],"initial queue service days":["પ્રારંભિક કતાર સેવા દિવસો","ప్రారంభ వరుస సేవా రోజులు"],"instructions":["સૂચનાઓ","సూచనలు"],"insufficient sample":["અપૂરતો નમૂનો","తగిన నమూనా లేదు"],"invitation history":["આમંત્રણ ઇતિહાસ","ఆహ్వాన చరిత్ర"],"lexical score":["શબ્દ મેળનો સ્કોર","పద సరిపోలిక స్కోరు"],"lifecycle bottlenecks":["જીવનચક્ર અવરોધો","జీవితచక్ర అడ్డంకులు"],"live gemini synthetic demonstration":["Gemini કૃત્રિમ પ્રદર્શન","Gemini కృత్రిమ ప్రదర్శన"],"live operational intelligence":["ચાલુ સંચાલન વિશ્લેષણ","ప్రస్తుత కార్యాచరణ విశ్లేషణ"],"load advisory intelligence":["સલાહ વિશ્લેષણ જુઓ","సలహా విశ్లేషణ చూడండి"],"load aggregate report":["સંયુક્ત અહેવાલ જુઓ","సమగ్ర నివేదిక చూడండి"],"load categories":["શ્રેણીઓ લોડ કરો","వర్గాలు లోడ్ చేయండి"],"load departments":["વિભાગો લોડ કરો","శాఖలు లోడ్ చేయండి"],"load failed events":["નિષ્ફળ ઘટનાઓ જુઓ","విఫల ఘటనలు చూడండి"],"load grievance details":["ફરિયાદની વિગતો જુઓ","ఫిర్యాదు వివరాలు చూడండి"],"load lifecycle and advisory intelligence":["જીવનચક્ર અને સલાહ જુઓ","జీవితచక్రం మరియు సలహా చూడండి"],"load operational details":["સંચાલન વિગતો જુઓ","కార్యాచరణ వివరాలు చూడండి"],"load service health":["સેવાની સ્થિતિ જુઓ","సేవ స్థితి చూడండి"],"load staff and invitation history":["કર્મચારી અને આમંત્રણ ઇતિહાસ જુઓ","సిబ్బంది, ఆహ్వాన చరిత్ర చూడండి"],"loaded cases":["લોડ થયેલી ફરિયાદો","లోడ్ చేసిన ఫిర్యాదులు"],"main navigation":["મુખ્ય નેવિગેશન","ప్రధాన నావిగేషన్"],"mark as read":["વાંચેલું ચિહ્નિત કરો","చదివినట్లు గుర్తించండి"],"mean hours":["સરેરાશ કલાક","సగటు గంటలు"],"net daily clearance":["ચોખ્ખું દૈનિક નિરાકરણ","నికర రోజువారీ పరిష్కారం"],"no candidates.":["કોઈ સૂચન નથી.","సూచనలు లేవు."],"no case intelligence available.":["ફરિયાદ વિશ્લેષણ ઉપલબ્ધ નથી.","ఫిర్యాదు విశ్లేషణ అందుబాటులో లేదు."],"no eligible officers available.":["પાત્ર અધિકારી ઉપલબ્ધ નથી.","అర్హ అధికారులు అందుబాటులో లేరు."],"no evidence order":["પુરાવાનો આદેશ નથી","ఆధార ఆదేశం లేదు"],"no failed events.":["નિષ્ફળ ઘટના નથી.","విఫల ఘటనలు లేవు."],"no grievances loaded. register a complaint or refresh your list.":["ફરિયાદો લોડ નથી. નવી ફરિયાદ નોંધાવો અથવા યાદી ફરી જુઓ.","ఫిర్యాదులు లోడ్ కాలేదు. నమోదు చేయండి లేదా జాబితాను రిఫ్రెష్ చేయండి."],"no historical evidence returned.":["ઐતિહાસિક પુરાવા મળ્યા નથી.","చారిత్రక ఆధారాలు లభించలేదు."],"no notifications loaded.":["સૂચનાઓ લોડ નથી.","సూచనలు లోడ్ కాలేదు."],"no open dependencies":["બાકી નિર્ભરતા નથી","పెండింగ్ ఆధారిత పనులు లేవు"],"no pending reviews. open the case queue to prepare a grievance.":["બાકી સમીક્ષા નથી. ફરિયાદ તૈયાર કરવા કતાર ખોલો.","పెండింగ్ సమీక్షలు లేవు. ఫిర్యాదు సిద్ధం చేయడానికి వరుస తెరవండి."],"no recorded execution yet.":["હજી અમલની નોંધ નથી.","ఇంకా అమలు నమోదు కాలేదు."],"no recorded steps.":["પગલાં નોંધાયા નથી.","దశలు నమోదు కాలేదు."],"no records.":["નોંધો નથી.","రికార్డులు లేవు."],"no scenario result.":["પરિસ્થિતિનું પરિણામ નથી.","అనుకరణ ఫలితం లేదు."],"no work order or assignment is executed without your confirmation.":["તમારી પુષ્ટિ વિના કાર્ય આદેશ કે સોંપણી અમલમાં નહીં આવે.","మీ నిర్ధారణ లేకుండా పని ఆదేశం లేదా కేటాయింపు అమలు కాదు."],"no work orders yet. select an approved grievance to begin.":["હજી કાર્ય આદેશ નથી. મંજૂર ફરિયાદ પસંદ કરો.","ఇంకా పని ఆదేశాలు లేవు. ఆమోదిత ఫిర్యాదు ఎంచుకోండి."],"official cpgrams portal":["સત્તાવાર CPGRAMS પોર્ટલ","అధికారిక CPGRAMS పోర్టల్"],"official contact information":["સત્તાવાર સંપર્ક માહિતી","అధికారిక సంప్రదింపు సమాచారం"],"oldest due event":["સૌથી જૂની બાકી ઘટના","అత్యంత పాత పెండింగ్ ఘటన"],"open case":["ફરિયાદ ખોલો","ఫిర్యాదు తెరవండి"],"open case lifecycle":["ફરિયાદની પ્રગતિ ખોલો","ఫిర్యాదు పురోగతి తెరవండి"],"open coordination":["સમન્વય ખોલો","సమన్వయం తెరవండి"],"open human assignment review":["માનવીય સોંપણી સમીક્ષા ખોલો","మానవ కేటాయింపు సమీక్ష తెరవండి"],"open pending review":["બાકી સમીક્ષા ખોલો","పెండింగ్ సమీక్ష తెరవండి"],"open resolution":["નિવારણ ખોલો","పరిష్కారం తెరవండి"],"operational failures and pending events":["સંચાલન નિષ્ફળતાઓ અને બાકી ઘટનાઓ","కార్యాచరణ వైఫల్యాలు, పెండింగ్ ఘటనలు"],"our approach":["અમારો અભિગમ","మా విధానం"],"our purpose":["અમારો હેતુ","మా ఉద్దేశ్యం"],"outbox health":["ઘટના કતારની સ્થિતિ","ఘటనల వరుస స్థితి"],"page":["પાનું","పేజీ"],"pending or unfinished departmental support":["બાકી અથવા અધૂરી વિભાગીય સહાય","పెండింగ్ లేదా అసంపూర్ణ శాఖ సహాయం"],"planning agent · advisory":["યોજના એજન્ટ · સલાહ","ప్రణాళిక ఏజెంట్ · సలహా"],"policy":["નીતિ","విధానం"],"policy and advisory decision":["નીતિ અને સલાહરૂપ નિર્ણય","విధానం మరియు సలహా నిర్ణయం"],"policy version":["નીતિ આવૃત્તિ","విధాన వెర్షన్"],"potential duplicates":["સંભવિત નકલો","సంభావ్య నకళ్లు"],"prepare for manual review":["માનવીય સમીક્ષા માટે તૈયાર કરો","మానవ సమీక్షకు సిద్ధం చేయండి"],"prerequisite work orders":["પૂર્વજરૂરી કાર્ય આદેશો","ముందస్తు పని ఆదేశాలు"],"propose resolution":["નિવારણ સૂચવો","పరిష్కారం ప్రతిపాదించండి"],"protected review":["સંરક્ષિત સમીક્ષા","రక్షిత సమీక్ష"],"prototype support":["પ્રોટોટાઇપ સહાય","ప్రోటోటైప్ సహాయం"],"published governance policies":["પ્રકાશિત શાસન નીતિઓ","ప్రచురిత పాలనా విధానాలు"],"queue clearance days":["કતાર ખાલી થવાના દિવસો","వరుస క్లియరెన్స్ రోజులు"],"read common questions":["સામાન્ય પ્રશ્નો વાંચો","సాధారణ ప్రశ్నలు చదవండి"],"reason code":["કારણ કોડ","కారణ కోడ్"],"reassign officer":["અધિકારી ફરી નિયુક્ત કરો","అధికారిని మళ్లీ కేటాయించండి"],"recommended next actions":["સૂચવેલ આગામી કાર્યવાહી","సూచించిన తదుపరి చర్యలు"],"record advisory review?":["સલાહ સમીક્ષા નોંધવી?","సలహా సమీక్ష నమోదు చేయాలా?"],"recorded agent stages":["નોંધાયેલા એજન્ટ તબક્કા","నమోదైన ఏజెంట్ దశలు"],"recorded assessment predates the current case version.":["નોંધાયેલ મૂલ્યાંકન હાલની ફરિયાદ આવૃત્તિ કરતાં જૂનું છે.","నమోదైన అంచనా ప్రస్తుత ఫిర్యాదు వెర్షన్ కంటే పాతది."],"recorded outcome":["નોંધાયેલ પરિણામ","నమోదైన ఫలితం"],"recorded workflow execution":["નોંધાયેલ કાર્યપ્રવાહ અમલ","నమోదైన కార్యప్రవాహ అమలు"],"recovery mode":["પુનઃપ્રાપ્તિ પદ્ધતિ","పునరుద్ధరణ విధానం"],"refresh cases":["ફરિયાદો ફરી લોડ કરો","ఫిర్యాదులు రిఫ్రెష్ చేయండి"],"refresh grievances":["ફરિયાદો ફરી લોડ કરો","ఫిర్యాదులు రిఫ్రెష్ చేయండి"],"refresh notifications":["સૂચનાઓ ફરી જુઓ","సూచనలు రిఫ్రెష్ చేయండి"],"refresh operations":["સંચાલન ફરી જુઓ","కార్యాచరణ రిఫ్రెష్ చేయండి"],"refresh queue":["કતાર ફરી જુઓ","వరుస రిఫ్రెష్ చేయండి"],"refresh requests":["વિનંતીઓ ફરી જુઓ","అభ్యర్థనలు రిఫ్రెష్ చేయండి"],"refresh work orders":["કાર્ય આદેશો ફરી જુઓ","పని ఆదేశాలు రిఫ్రెష్ చేయండి"],"registration progress":["નોંધણી પ્રગતિ","నమోదు పురోగతి"],"related entity":["સંબંધિત એકમ","సంబంధిత అంశం"],"remove evidence":["પુરાવો દૂર કરો","ఆధారం తొలగించండి"],"reports":["અહેવાલો","నివేదికలు"],"request clarification":["સ્પષ્ટતા માગો","వివరణ కోరండి"],"request departmental support":["વિભાગીય સહાય માગો","శాఖ సహాయం కోరండి"],"requeue this failed event?":["નિષ્ફળ ઘટના ફરી કતારમાં મૂકવી?","విఫల ఘటనను మళ్లీ వరుసలో పెట్టాలా?"],"resolution summary":["નિવારણ સારાંશ","పరిష్కార సారాంశం"],"response or decision reason":["જવાબ કે નિર્ણયનું કારણ","సమాధానం లేదా నిర్ణయ కారణం"],"retry advisory processing":["સલાહ પ્રક્રિયા ફરી કરો","సలహా ప్రక్రియ మళ్లీ ప్రయత్నించండి"],"retry event":["ઘટના ફરી ચલાવો","ఘటన మళ్లీ ప్రయత్నించండి"],"review reason (required)":["સમીક્ષાનું કારણ (જરૂરી)","సమీక్ష కారణం (తప్పనిసరి)"],"review status":["સમીક્ષા સ્થિતિ","సమీక్ష స్థితి"],"review the transcript before saving.":["સાચવતા પહેલાં લખાણ તપાસો.","సేవ్ చేసే ముందు వచనాన్ని పరిశీలించండి."],"revoke":["રદ કરો","రద్దు చేయండి"],"revoke invitation?":["આમંત્રણ રદ કરવું?","ఆహ్వానం రద్దు చేయాలా?"],"role":["ભૂમિકા","పాత్ర"],"root-cause hypotheses and anomaly candidates":["સંભવિત મૂળ કારણો અને અસામાન્યતા","సంభావ్య మూల కారణాలు, అసాధారణతలు"],"run gemini assessment":["Gemini મૂલ્યાંકન ચલાવો","Gemini అంచనా అమలు చేయండి"],"run scenario":["પરિસ્થિતિ અનુસરણ ચલાવો","అనుకరణ అమలు చేయండి"],"sla days":["સેવા મુદતના દિવસો","సేవా గడువు రోజులు"],"sla performance":["સેવા મુદત કામગીરી","సేవా గడువు పనితీరు"],"sla risk":["મુદતનું જોખમ","గడువు ప్రమాదం"],"save scope":["અધિકારક્ષેત્ર સાચવો","పరిధి సేవ్ చేయండి"],"search cases":["ફરિયાદો શોધો","ఫిర్యాదులు వెతకండి"],"select a grievance":["ફરિયાદ પસંદ કરો","ఫిర్యాదు ఎంచుకోండి"],"select an example":["ઉદાહરણ પસંદ કરો","ఉదాహరణ ఎంచుకోండి"],"select an order above":["ઉપરનો કાર્ય આદેશ પસંદ કરો","పై పని ఆదేశం ఎంచుకోండి"],"select graph node":["આલેખ નોડ પસંદ કરો","గ్రాఫ్ నోడ్ ఎంచుకోండి"],"select grievance":["ફરિયાદ પસંદ કરો","ఫిర్యాదు ఎంచుకోండి"],"select order":["કાર્ય આદેશ પસંદ કરો","పని ఆదేశం ఎంచుకోండి"],"selected case":["પસંદ કરેલી ફરિયાદ","ఎంచుకున్న ఫిర్యాదు"],"selected work order":["પસંદ કરેલો કાર્ય આદેશ","ఎంచుకున్న పని ఆదేశం"],"service boundaries":["સેવાની મર્યાદાઓ","సేవ పరిమితులు"],"service health":["સેવાની સ્થિતિ","సేవ స్థితి"],"showing relationships":["સંબંધો બતાવી રહ્યું છે","సంబంధాలు చూపిస్తోంది"],"source":["સ્રોત","మూలం"],"source reference":["સ્રોત સંદર્ભ","మూల సూచిక"],"staff":["કર્મચારી","సిబ్బంది"],"staff accounts":["કર્મચારી ખાતાં","సిబ్బంది ఖాతాలు"],"staff administration":["કર્મચારી સંચાલન","సిబ్బంది నిర్వహణ"],"staff invitations":["કર્મચારી આમંત્રણો","సిబ్బంది ఆహ్వానాలు"],"staff role":["કર્મચારી ભૂમિકા","సిబ్బంది పాత్ర"],"staffing sensitivity":["કર્મચારી ક્ષમતા સંવેદનશીલતા","సిబ్బంది సామర్థ్య సున్నితత్వం"],"stage":["તબક્કો","దశ"],"start work":["કાર્ય શરૂ કરો","పని ప్రారంభించండి"],"status":["સ્થિતિ","స్థితి"],"submit clarification":["સ્પષ્ટતા મોકલો","వివరణ సమర్పించండి"],"submit this action?":["આ કાર્યવાહી મોકલવી?","ఈ చర్య సమర్పించాలా?"],"submit this human decision?":["આ માનવીય નિર્ણય મોકલવો?","ఈ మానవ నిర్ణయం సమర్పించాలా?"],"support requests":["સહાય વિનંતીઓ","సహాయ అభ్యర్థనలు"],"supporting department":["સહાયક વિભાગ","సహాయక శాఖ"],"synthetic example":["કૃત્રિમ ઉદાહરણ","కృత్రిమ ఉదాహరణ"],"synthetic historical analytics":["કૃત્રિમ ઐતિહાસિક વિશ્લેષણ","కృత్రిమ చారిత్రక విశ్లేషణ"],"synthetic historical references are not proof of current conditions.":["કૃત્રિમ ઐતિહાસિક સંદર્ભ હાલની સ્થિતિનો પુરાવો નથી.","కృత్రిమ చారిత్రక సూచనలు ప్రస్తుత పరిస్థితులకు ఆధారం కావు."],"synthetic historical relationships; not verified causation.":["કૃત્રિમ ઐતિહાસિક સંબંધો; પ્રમાણિત કારણ નથી.","కృత్రిమ చారిత్రక సంబంధాలు; నిర్ధారిత కారణం కాదు."],"trace reference":["ટ્રેસ સંદર્ભ","ట్రేస్ సూచిక"],"type":["પ્રકાર","రకం"],"update staff permissions?":["કર્મચારી પરવાનગી બદલવી?","సిబ్బంది అనుమతులు నవీకరించాలా?"],"update work order? server checks dependencies.":["કાર્ય આદેશ બદલવો? સર્વર નિર્ભરતા તપાસે છે.","పని ఆదేశం నవీకరించాలా? సర్వర్ ఆధారిత పనులను తనిఖీ చేస్తుంది."],"use suggested work-order draft":["સૂચવેલો કાર્ય આદેશ મસૂદો વાપરો","సూచించిన పని ఆదేశం ముసాయిదా వాడండి"],"use the official public grievance service for real complaints.":["વાસ્તવિક ફરિયાદ માટે સત્તાવાર સેવા વાપરો.","నిజమైన ఫిర్యాదులకు అధికారిక సేవ వాడండి."],"version":["આવૃત્તિ","వెర్షన్"],"voice recognition may send audio to your browser speech service. use fictional demonstration information only. continue?":["અવાજ ઓળખ બ્રાઉઝરની વાણી સેવા પર અવાજ મોકલી શકે છે. માત્ર કલ્પિત પ્રદર્શન માહિતી વાપરો. ચાલુ રાખવું?","వాయిస్ గుర్తింపు బ్రౌజర్ స్పీచ్ సేవకు ఆడియో పంపవచ్చు. కల్పిత ప్రదర్శన సమాచారం మాత్రమే వాడండి. కొనసాగించాలా?"],"voice recognition unavailable. type your complaint instead.":["અવાજ ઓળખ ઉપલબ્ધ નથી. ફરિયાદ લખો.","వాయిస్ గుర్తింపు అందుబాటులో లేదు. ఫిర్యాదును టైప్ చేయండి."],"waiting for recorded progress…":["નોંધાયેલી પ્રગતિની રાહ…","నమోదైన పురోగతి కోసం వేచి ఉంది…"],"what happens behind the scenes?":["પડદા પાછળ શું થાય છે?","వెనుక ఏమి జరుగుతుంది?"],"what-if simulation — no live changes":["પરિસ્થિતિ અનુસરણ — વાસ્તવિક ફેરફાર નહીં","అనుకరణ — ప్రత్యక్ష మార్పులు లేవు"],"work order title":["કાર્ય આદેશનું શીર્ષક","పని ఆదేశం శీర్షిక"],"work orders":["કાર્ય આદેશો","పని ఆదేశాలు"],"worker":["કાર્યપ્રવાહ સેવા","కార్యప్రవాహ సేవ"],"workflow health":["કાર્યપ્રવાહ સ્થિતિ","కార్యప్రవాహ స్థితి"],"workspace overview":["કાર્યક્ષેત્રની ઝલક","కార్యస్థల అవలోకనం"],"minimum sample":["ન્યૂનતમ નમૂનો","కనీస నమూనా"],"agriculture department":["કૃષિ વિભાગ","వ్యవసాయ శాఖ"],"animal husbandry department":["પશુપાલન વિભાગ","పశుసంవర్ధక శాఖ"],"disaster management cell":["આપત્તિ વ્યવસ્થાપન કક્ષ","విపత్తు నిర్వహణ విభాగం"],"district child protection unit":["જિલ્લા બાળ સંરક્ષણ એકમ","జిల్లా బాలల రక్షణ విభాగం"],"district grievance coordination cell":["જિલ્લા ફરિયાદ સમન્વય કક્ષ","జిల్లా ఫిర్యాదు సమన్వయ విభాగం"],"district women support cell":["જિલ્લા મહિલા સહાય કક્ષ","జిల్లా మహిళా సహాయ విభాగం"],"education department":["શિક્ષણ વિભાગ","విద్యా శాఖ"],"electricity distribution department":["વીજ વિતરણ વિભાગ","విద్యుత్ పంపిణీ శాఖ"],"food and civil supplies department":["અન્ન અને નાગરિક પુરવઠા વિભાગ","ఆహార, పౌర సరఫరాల శాఖ"],"municipal administration":["નગર વહીવટ","పురపాలక పరిపాలన"],"police / public safety liaison":["પોલીસ / જાહેર સુરક્ષા સંપર્ક","పోలీసు / ప్రజా భద్రత సమన్వయం"],"public health department":["જાહેર આરોગ્ય વિભાગ","ప్రజా ఆరోగ్య శాఖ"],"public works department":["જાહેર બાંધકામ વિભાગ","ప్రజా పనుల శాఖ"],"revenue department":["મહેસૂલ વિભાગ","రెవెన్యూ శాఖ"],"rural development department":["ગ્રામ વિકાસ વિભાગ","గ్రామీణాభివృద్ధి శాఖ"],"sanitation department":["સ્વચ્છતા વિભાગ","పారిశుధ్య శాఖ"],"social justice department":["સામાજિક ન્યાય વિભાગ","సామాజిక న్యాయ శాఖ"],"transport department":["પરિવહન વિભાગ","రవాణా శాఖ"],"water supply department":["પાણી પુરવઠા વિભાગ","నీటి సరఫరా శాఖ"],"women and child development department":["મહિલા અને બાળ વિકાસ વિભાગ","మహిళా శిశు అభివృద్ధి శాఖ"],"classification":["વર્ગીકરણ","వర్గీకరణ"],"retrieval":["પુરાવા શોધ","ఆధారాల శోధన"],"verification":["ચકાસણી","ధృవీకరణ"],"risk":["જોખમ","ప్రమాదం"],"recommendation":["સૂચન","సూచన"],"created":["બનાવ્યું","సృష్టించబడింది"],"failed":["નિષ્ફળ","విఫలమైంది"],"running":["ચાલુ","నడుస్తోంది"],"warning":["ચેતવણી","హెచ్చరిక"],"breached":["મુદત વીતેલી","గడువు మించిపోయింది"],"enrichment pending":["વિશ્લેષણ બાકી","విశ్లేషణ పెండింగ్"],"enrichment delayed":["વિશ્લેષણ મોડું","విశ్లేషణ ఆలస్యం"],"awaiting dependency":["નિર્ભરતાની રાહ","ఆధారిత పని కోసం వేచి ఉంది"],"human review required":["માનવીય સમીક્ષા જરૂરી","మానవ సమీక్ష అవసరం"],"clarification required":["સ્પષ્ટતા જરૂરી","వివరణ అవసరం"],"within sla":["મુદતની અંદર","గడువులో"],"due soon":["મુદત નજીક","గడువు సమీపంలో"],"overdue":["મુદત વીતેલી","గడువు మించింది"],"unknown":["અજ્ઞાત","తెలియదు"],"recent activity":["તાજેતરની પ્રવૃત્તિ","ఇటీవలి కార్యాచరణ"],"recent error":["તાજેતરની ભૂલ","ఇటీవలి లోపం"],"unconfirmed":["અપુષ્ટ","నిర్ధారణ కాలేదు"],"not configured":["ગોઠવેલું નથી","కాన్ఫిగర్ కాలేదు"],"configured (not tested)":["ગોઠવેલું (ચકાસ્યું નથી)","కాన్ఫిగర్ చేయబడింది (పరీక్షించలేదు)"],"last request succeeded":["છેલ્લી વિનંતી સફળ","చివరి అభ్యర్థన విజయవంతం"],"last request failed":["છેલ્લી વિનંતી નિષ્ફળ","చివరి అభ్యర్థన విఫలమైంది"],"published":["પ્રકાશિત","ప్రచురించబడింది"],"dead letter":["નિષ્ફળ ઘટના","విఫల ఘటన"],"suggested":["સૂચવેલું","సూచించబడింది"],"confirmed":["પુષ્ટિ થયેલી","నిర్ధారించబడింది"],"cancelled":["રદ","రద్దు"],"active":["સક્રિય","సక్రియం"],"expired":["સમાપ્ત","గడువు ముగిసింది"],"revoked":["રદ","రద్దు"],"read":["વાંચેલું","చదివారు"],"investigate":["તપાસ કરો","పరిశీలించండి"],"dismiss":["નકારો","తిరస్కరించండి"],"unreviewed":["સમીક્ષા બાકી","సమీక్ష కాలేదు"],"unavailable":["ઉપલબ્ધ નથી","అందుబాటులో లేదు"],"yes":["હા","అవును"],"no":["ના","కాదు"],"deactivate":["નિષ્ક્રિય કરો","నిష్క్రియం చేయండి"],"reactivate":["ફરી સક્રિય કરો","మళ్లీ సక్రియం చేయండి"],"no matching cases.":["મેળ ખાતી ફરિયાદ નથી.","సరిపోలే ఫిర్యాదులు లేవు."],"request failed.":["વિનંતી નિષ્ફળ.","అభ్యర్థన విఫలమైంది."],"your session expired. sign in again.":["સત્ર સમાપ્ત. ફરી સાઇન ઇન કરો.","సెషన్ ముగిసింది. మళ్లీ ప్రవేశించండి."],"your account does not have permission for this action.":["ખાતાને આ કાર્યવાહી માટે પરવાનગી નથી.","ఈ చర్యకు మీ ఖాతాకు అనుమతి లేదు."],"state changed. reload the record before retrying.":["સ્થિતિ બદલાઈ. ફરી પ્રયત્ન પહેલાં નોંધ લોડ કરો.","స్థితి మారింది. మళ్లీ ప్రయత్నించే ముందు రికార్డు లోడ్ చేయండి."],"service temporarily unavailable. try again later.":["સેવા અસ્થાયી રીતે ઉપલબ્ધ નથી. પછી પ્રયત્ન કરો.","సేవ తాత్కాలికంగా అందుబాటులో లేదు. తర్వాత ప్రయత్నించండి."]});
Object.assign(regionalCatalog,{"a primary department requests support; the receiving department accepts using its own permissions.":["મુખ્ય વિભાગ સહાય માગે છે; પ્રાપ્તકર્તા વિભાગ પોતાની પરવાનગીથી સ્વીકારે છે.","ప్రధాన శాఖ సహాయం కోరుతుంది; స్వీకరించే శాఖ తన అనుమతులతో అంగీకరిస్తుంది."],"a student-built hackfusion prototype exploring accessible civic grievance management, accountable ai assistance and transparent public-service workflows.":["સુલભ ફરિયાદ વ્યવસ્થાપન, જવાબદાર એઆઈ અને પારદર્શક સેવાઓ માટે વિદ્યાર્થી નિર્મિત HackFusion પ્રોટોટાઇપ.","అందుబాటు ఫిర్యాదు నిర్వహణ, బాధ్యతాయుత ఏఐ, పారదర్శక సేవలను అన్వేషించే విద్యార్థుల HackFusion నమూనా."],"authorized reviewers examine the complaint and applicable policy. approved assignments proceed to department work, resolution review and citizen confirmation. a dispute may lead to independent review and reopening.":["અધિકૃત સમીક્ષકો ફરિયાદ અને નીતિ તપાસે છે. મંજૂર સોંપણી પછી વિભાગીય કાર્ય, નિવારણ સમીક્ષા અને નાગરિક પુષ્ટિ થાય છે. વાંધા પર સ્વતંત્ર સમીક્ષા અને ફરી ખોલવું શક્ય છે.","అధికార సమీక్షకులు ఫిర్యాదు, విధానాన్ని పరిశీలిస్తారు. ఆమోదిత కేటాయింపు తరువాత శాఖ పని, పరిష్కార సమీక్ష, పౌర నిర్ధారణ జరుగుతాయి. అభ్యంతరం వల్ల స్వతంత్ర సమీక్ష, పునఃప్రారంభం జరగవచ్చు."],"bars compare disclosed counts within each section. hidden counts are not zero.":["દરેક વિભાગમાં જાહેર કરેલી સંખ્યાઓની સરખામણી થાય છે. છુપાવેલી સંખ્યા શૂન્ય નથી.","ప్రతి విభాగంలో వెల్లడించిన సంఖ్యలను పోలుస్తారు. దాచిన సంఖ్యలు సున్నా కావు."],"citizen registration is open. staff registration creates an identity but privileged access requires approval.":["નાગરિક નોંધણી ખુલ્લી છે. કર્મચારી નોંધણી ઓળખ બનાવે છે, ખાસ પ્રવેશ માટે મંજૂરી જરૂરી છે.","పౌర నమోదు అందుబాటులో ఉంది. సిబ్బంది నమోదుతో గుర్తింపు ఏర్పడుతుంది; ప్రత్యేక ప్రవేశానికి అనుమతి అవసరం."],"for privacy, tracking is available only to the account that submitted the complaint. open your citizen workspace and use my grievances or find grievance.":["ગોપનીયતા માટે ફરિયાદની સ્થિતિ માત્ર તે નોંધાવનાર ખાતાને દેખાય છે. નાગરિક કાર્યક્ષેત્રમાં મારી ફરિયાદો અથવા ફરિયાદ શોધો વાપરો.","గోప్యత కోసం ఫిర్యాదు సమర్పించిన ఖాతాకే స్థితి కనిపిస్తుంది. పౌర కార్యస్థలంలో నా ఫిర్యాదులు లేదా ఫిర్యాదు వెతకండి వాడండి."],"for technical issues, contact the project team through your hackathon coordinator. include the page name, error message and steps to reproduce, without personal information or tokens. no dedicated support mailbox has been configured.":["તકનીકી સમસ્યાઓ માટે હેકાથોન સંયોજક દ્વારા પ્રોજેક્ટ ટીમનો સંપર્ક કરો. પાનું, ભૂલ અને તેને ફરી ઉત્પન્ન કરવાના પગલાં જણાવો. અંગત માહિતી કે ટોકન ન આપો. અલગ સહાય ઇમેઇલ નથી.","సాంకేతిక సమస్యలకు హ్యాకథాన్ సమన్వయకర్త ద్వారా ప్రాజెక్టు బృందాన్ని సంప్రదించండి. పేజీ, లోపం, పునరుత్పత్తి దశలు ఇవ్వండి. వ్యక్తిగత సమాచారం లేదా టోకెన్లు ఇవ్వవద్దు. ప్రత్యేక సహాయ మెయిల్ ఏర్పాటు చేయలేదు."],"generate a single-use, role-specific invitation for a trusted staff member. share it privately; the code is displayed only once.":["વિશ્વસનીય કર્મચારી માટે એકવાર વાપરી શકાય એવું ભૂમિકા-વિશિષ્ટ આમંત્રણ બનાવો. ખાનગી રીતે આપો; કોડ એકવાર જ દેખાશે.","విశ్వసనీయ సిబ్బందికి ఒకసారి ఉపయోగించే పాత్ర-నిర్దిష్ట ఆహ్వానం సృష్టించండి. ప్రైవేటుగా పంచుకోండి; కోడ్ ఒక్కసారే కనిపిస్తుంది."],"human authorization, role-based access, audit history and explicit citizen confirmation are central to the design.":["માનવીય મંજૂરી, ભૂમિકા આધારિત પ્રવેશ, ઓડિટ ઇતિહાસ અને નાગરિકની સ્પષ્ટ પુષ્ટિ મૂળભૂત છે.","మానవ అనుమతి, పాత్ర ఆధారిత ప్రవేశం, ఆడిట్ చరిత్ర, పౌర స్పష్ట నిర్ధారణ ప్రధాన అంశాలు."],"only approved synthetic dataset text is sent to gemini. no real citizen details are sent. results are advisory and do not change any case.":["માત્ર મંજૂર કૃત્રિમ માહિતી Gemini ને મોકલાય છે. સાચી નાગરિક વિગતો મોકલાતી નથી. પરિણામો સલાહરૂપ છે, ફરિયાદ બદલતા નથી.","ఆమోదిత కృత్రిమ డేటా మాత్రమే Geminiకి పంపబడుతుంది. నిజమైన పౌర వివరాలు పంపరు. ఫలితాలు సలహా మాత్రమే; కేసును మార్చవు."],"recorded workflow and service observations. refreshes every 20 seconds while open.":["નોંધાયેલ કાર્યપ્રવાહ અને સેવા સ્થિતિ. ખુલ્લું હોય ત્યારે દર 20 સેકંડે અપડેટ.","నమోదైన కార్యప్రవాహం, సేవ స్థితి. తెరిచి ఉన్నప్పుడు ప్రతి 20 సెకన్లకు నవీకరణ."],"refreshes from recorded server state every 12 seconds while open.":["ખુલ્લું હોય ત્યારે દર 12 સેકંડે સર્વરની નોંધાયેલ સ્થિતિ અપડેટ થાય છે.","తెరిచి ఉన్నప్పుడు ప్రతి 12 సెకన్లకు సర్వర్‌లో నమోదైన స్థితి నవీకరించబడుతుంది."],"requires dedicated recovery permission. retry only after the underlying failure is resolved.":["વિશેષ પુનઃપ્રાપ્તિ પરવાનગી જરૂરી છે. મૂળ ભૂલ દૂર થયા પછી જ ફરી પ્રયત્ન કરો.","ప్రత్యేక పునరుద్ధరణ అనుమతి అవసరం. మూల లోపం పరిష్కరించిన తర్వాతే మళ్లీ ప్రయత్నించండి."],"select a case to open its authorized actions. refresh to see new assignments.":["અધિકૃત કાર્યવાહી માટે ફરિયાદ પસંદ કરો. નવી સોંપણી જોવા ફરી લોડ કરો.","అనుమతించిన చర్యలకు కేసును ఎంచుకోండి. కొత్త కేటాయింపుల కోసం రిఫ్రెష్ చేయండి."],"select a grievance in department execution before coordinating.":["સમન્વય પહેલાં વિભાગીય કાર્યમાં ફરિયાદ પસંદ કરો.","సమన్వయానికి ముందు శాఖ కార్యాచరణలో ఫిర్యాదు ఎంచుకోండి."],"this prototype does not connect to government grievance systems or guarantee a real-world resolution. historical intelligence is based on synthetic records.":["આ પ્રોટોટાઇપ સરકારી ફરિયાદ પ્રણાલી સાથે જોડાયેલો નથી અને વાસ્તવિક નિવારણની ખાતરી આપતો નથી. ઐતિહાસિક વિશ્લેષણ કૃત્રિમ નોંધો પર આધારિત છે.","ఈ నమూనా ప్రభుత్వ ఫిర్యాదు వ్యవస్థలకు అనుసంధానించబడలేదు; నిజమైన పరిష్కారానికి హామీ లేదు. చారిత్రక విశ్లేషణ కృత్రిమ రికార్డుల ఆధారంగా ఉంటుంది."],"tools for citizens, reviewers and operational teams.":["નાગરિકો, સમીક્ષકો અને કાર્યકારી ટીમો માટે સાધનો.","పౌరులు, సమీక్షకులు, కార్యాచరణ బృందాలకు సాధనాలు."],"use synthetic demonstration information only. authentication is handled by the configured identity provider. grievance access is restricted by account permissions. do not enter confidential documents, identity numbers or passwords. ai processing and analytics are subject to application safeguards; this prototype is not a certified government service.":["માત્ર કૃત્રિમ પ્રદર્શન માહિતી વાપરો. ઓળખ પ્રદાતા પ્રમાણીકરણ કરે છે. ફરિયાદ પ્રવેશ ખાતાની પરવાનગીથી મર્યાદિત છે. ગોપનીય દસ્તાવેજો, ઓળખ નંબર કે પાસવર્ડ ન નાખો. એઆઈ અને વિશ્લેષણ સુરક્ષા નિયમોને આધીન છે; આ પ્રમાણિત સરકારી સેવા નથી.","కృత్రిమ ప్రదర్శన సమాచారం మాత్రమే వాడండి. గుర్తింపు ప్రదాత ధృవీకరణ నిర్వహిస్తారు. ఫిర్యాదు ప్రవేశం ఖాతా అనుమతులకు పరిమితం. రహస్య పత్రాలు, గుర్తింపు సంఖ్యలు లేదా పాస్‌వర్డ్‌లు నమోదు చేయవద్దు. ఏఐ విశ్లేషణ భద్రతా నియమాలకు లోబడి ఉంటుంది; ఇది ధృవీకృత ప్రభుత్వ సేవ కాదు."],"use your separate staff account and enter the invitation code provided by your administrator. registration does not grant staff permissions.":["અલગ કર્મચારી ખાતું અને સંચાલકે આપેલો આમંત્રણ કોડ વાપરો. માત્ર નોંધણીથી કર્મચારી પરવાનગી મળતી નથી.","ప్రత్యేక సిబ్బంది ఖాతా, నిర్వాహకుడు ఇచ్చిన ఆహ్వాన కోడ్ వాడండి. నమోదు మాత్రమే సిబ్బంది అనుమతులు ఇవ్వదు."],"guided registration":["માર્ગદર્શિત નોંધણી","మార్గదర్శక నమోదు"],"save a draft and verify your details before submitting.":["મોકલતા પહેલાં મસૂદો સાચવો અને વિગતો તપાસો.","సమర్పించే ముందు ముసాయిదాను సేవ్ చేసి వివరాలు తనిఖీ చేయండి."],"transparent tracking":["પારદર્શક સ્થિતિ","పారదర్శక స్థితి"],"follow your own grievance history and resolution status.":["તમારી ફરિયાદનો ઇતિહાસ અને નિવારણની સ્થિતિ જુઓ.","మీ ఫిర్యాదు చరిత్ర, పరిష్కార స్థితి చూడండి."],"human oversight":["માનવીય દેખરેખ","మానవ పర్యవేక్షణ"],"ai suggestions assist authorized reviewers; people remain responsible for decisions.":["એઆઈ સૂચનો અધિકૃત સમીક્ષકોને મદદ કરે છે; નિર્ણયની જવાબદારી લોકોની છે.","ఏఐ సూచనలు అధికార సమీక్షకులకు సహాయపడతాయి; నిర్ణయాలకు మనుషులే బాధ్యత వహిస్తారు."],"authorized teams coordinate work orders and dependencies.":["અધિકૃત ટીમો કાર્ય આદેશો અને નિર્ભરતા સંભાળે છે.","అధికార బృందాలు పని ఆదేశాలు, ఆధారిత పనులను సమన్వయం చేస్తాయి."],"multilingual workspace":["બહુભાષી કાર્યક્ષેત્ર","బహుభాషా కార్యస్థలం"],"civic intelligence":["નાગરિક વિશ્લેષણ","పౌర విశ్లేషణ"],"synthetic historical analysis supports investigation, not automatic spending or enforcement.":["કૃત્રિમ ઐતિહાસિક વિશ્લેષણ તપાસમાં મદદ કરે છે, આપમેળે ખર્ચ કે અમલમાં નહીં.","కృత్రిమ చారిత్రక విశ్లేషణ పరిశోధనకు సహాయపడుతుంది; స్వయంచాలక ఖర్చు లేదా అమలుకు కాదు."],"is this an official government service?":["શું આ સત્તાવાર સરકારી સેવા છે?","ఇది అధికారిక ప్రభుత్వ సేవా?"],"jansahayak ai is an independent student project for demonstration. use cpgrams for actual government grievances.":["JanSahayak AI સ્વતંત્ર વિદ્યાર્થી પ્રદર્શન પ્રોજેક્ટ છે. વાસ્તવિક સરકારી ફરિયાદ માટે CPGRAMS વાપરો.","JanSahayak AI స్వతంత్ర విద్యార్థి ప్రదర్శన ప్రాజెక్టు. నిజమైన ప్రభుత్వ ఫిర్యాదులకు CPGRAMS వాడండి."],"how do i register a complaint?":["ફરિયાદ કેવી રીતે નોંધાવું?","ఫిర్యాదును ఎలా నమోదు చేయాలి?"],"sign in, open your citizen workspace, save your profile, describe the issue, save a draft and confirm it.":["સાઇન ઇન કરો, નાગરિક કાર્યક્ષેત્ર ખોલો, પ્રોફાઇલ સાચવો, સમસ્યા લખો, મસૂદો સાચવો અને પુષ્ટિ કરો.","ప్రవేశించి పౌర కార్యస్థలం తెరవండి, ప్రొఫైల్ సేవ్ చేయండి, సమస్య వివరించండి, ముసాయిదా సేవ్ చేసి నిర్ధారించండి."],"how do i track a complaint?":["ફરિયાદની સ્થિતિ કેવી રીતે જોઉં?","ఫిర్యాదు స్థితిని ఎలా చూడాలి?"],"sign in to the same account and open my grievances. you can also search using your tracking reference.":["એ જ ખાતામાં સાઇન ઇન કરી મારી ફરિયાદો ખોલો. ફરિયાદ નંબરથી પણ શોધી શકો છો.","అదే ఖాతాలో ప్రవేశించి నా ఫిర్యాదులు తెరవండి. ఫిర్యాదు సంఖ్యతో కూడా వెతకవచ్చు."],"can i change a draft?":["મસૂદો બદલી શકું?","ముసాయిదాను మార్చవచ్చా?"],"yes, before confirmation. check the updated details before submitting.":["હા, પુષ્ટિ પહેલાં. મોકલતા પહેલાં બદલેલી વિગતો તપાસો.","అవును, నిర్ధారణకు ముందు. సమర్పించే ముందు నవీకరించిన వివరాలను తనిఖీ చేయండి."],"what if the resolution is unsatisfactory?":["નિવારણ સંતોષકારક ન હોય તો?","పరిష్కారం సంతృప్తికరంగా లేకపోతే?"],"open the resolution and submit a dispute with a reason. an authorized reviewer must assess it.":["નિવારણ ખોલો અને કારણ સાથે વાંધો નોંધાવો. અધિકૃત સમીક્ષક તપાસશે.","పరిష్కారం తెరిచి కారణంతో అభ్యంతరం నమోదు చేయండి. అధికార సమీక్షకుడు పరిశీలిస్తారు."],"why can i only see the citizen workspace?":["મને માત્ર નાગરિક કાર્યક્ષેત્ર કેમ દેખાય છે?","నాకు పౌర కార్యస్థలం మాత్రమే ఎందుకు కనిపిస్తోంది?"],"new accounts receive citizen access. staff workspaces require permission assigned by an authorized administrator.":["નવા ખાતાને નાગરિક પ્રવેશ મળે છે. કર્મચારી કાર્યક્ષેત્ર માટે અધિકૃત સંચાલકની પરવાનગી જરૂરી છે.","కొత్త ఖాతాలకు పౌర ప్రవేశం ఉంటుంది. సిబ్బంది కార్యస్థలాలకు అధికార నిర్వాహకుడి అనుమతి అవసరం."],"does ai make final decisions?":["શું એઆઈ અંતિમ નિર્ણય કરે છે?","ఏఐ తుది నిర్ణయాలు తీసుకుంటుందా?"],"no. ai recommendations are advisory and protected decisions require human authorization.":["ના. એઆઈ સૂચનો સલાહરૂપ છે, સંરક્ષિત નિર્ણયો માટે માનવીય મંજૂરી જરૂરી છે.","కాదు. ఏఐ సూచనలు సలహా మాత్రమే; రక్షిత నిర్ణయాలకు మానవ అనుమతి అవసరం."],"should i enter real personal information?":["શું સાચી અંગત માહિતી નાખવી?","నిజమైన వ్యక్తిగత సమాచారం నమోదు చేయాలా?"],"no. use fictional demonstration data. never enter passwords, identity numbers or confidential information.":["ના. કલ્પિત પ્રદર્શન માહિતી વાપરો. પાસવર્ડ, ઓળખ નંબર કે ગોપનીય માહિતી ન નાખો.","కాదు. కల్పిత ప్రదర్శన సమాచారం వాడండి. పాస్‌వర్డ్‌లు, గుర్తింపు సంఖ్యలు, రహస్య సమాచారం నమోదు చేయవద్దు."],"register and track grievances":["ફરિયાદ નોંધાવો અને સ્થિતિ જુઓ","ఫిర్యాదులు నమోదు చేసి స్థితి చూడండి"],"review evidence and ai recommendations":["પુરાવા અને એઆઈ સૂચનો તપાસો","ఆధారాలు, ఏఐ సూచనలు పరిశీలించండి"],"manage assignments and work orders":["સોંપણી અને કાર્ય આદેશો સંભાળો","కేటాయింపులు, పని ఆదేశాలు నిర్వహించండి"],"district intelligence and recovery":["જિલ્લા વિશ્લેષણ અને પુનઃપ્રાપ્તિ","జిల్లా విశ్లేషణ, పునరుద్ధరణ"],"human review":["માનવીય સમીક્ષા","మానవ సమీక్ష"],"required":["જરૂરી","అవసరం"],"check policy":["નીતિ તપાસો","విధానం తనిఖీ చేయండి"],"workflow runs":["કાર્યપ્રવાહ સંખ્યા","కార్యప్రవాహాల సంఖ్య"],"pending events":["બાકી ઘટનાઓ","పెండింగ్ ఘటనలు"],"failed workflows":["નિષ્ફળ કાર્યપ્રવાહ","విఫల కార్యప్రవాహాలు"],"operational data; protected cases excluded from civic metrics.":["સંચાલન માહિતી; સંરક્ષિત ફરિયાદો નાગરિક માપદંડમાંથી બાકાત.","కార్యాచరణ డేటా; రక్షిత కేసులు పౌర గణాంకాల నుండి మినహాయించబడ్డాయి."],"null means fewer than five observations.":["ખાલી મૂલ્ય એટલે પાંચથી ઓછા અવલોકનો.","ఖాళీ విలువ అంటే ఐదు కంటే తక్కువ పరిశీలనలు."],"stage durations use completed intervals only; open cases are not timed here.":["તબક્કાના સમયગાળા માત્ર પૂર્ણ અંતરાલ પર આધારિત છે; ખુલ્લી ફરિયાદનો સમય અહીં નથી.","దశ కాలవ్యవధులు పూర్తయిన అంతరాలకే; తెరిచిన కేసుల సమయం ఇక్కడ లేదు."],"these indicators do not establish individual misconduct.":["આ સૂચકો વ્યક્તિગત ગેરવર્તન સાબિત કરતા નથી.","ఈ సూచికలు వ్యక్తిగత దుర్వ్యవహారాన్ని నిర్ధారించవు."],"confirm approved assignment":["મંજૂર સોંપણીની પુષ્ટિ કરો","ఆమోదిత కేటాయింపును నిర్ధారించండి"],"designate an eligible officer":["પાત્ર અધિકારી નિયુક્ત કરો","అర్హ అధికారిని నియమించండి"],"obtain officer acknowledgement":["અધિકારીની સ્વીકૃતિ મેળવો","అధికారి ధృవీకరణ పొందండి"],"complete departmental support":["વિભાગીય સહાય પૂર્ણ કરો","శాఖ సహాయం పూర్తి చేయండి"],"review work order dependencies":["કાર્ય આદેશની નિર્ભરતા તપાસો","పని ఆదేశ ఆధారిత పనులు పరిశీలించండి"],"prepare an inspection work order":["તપાસનો કાર્ય આદેશ તૈયાર કરો","తనిఖీ పని ఆదేశం సిద్ధం చేయండి"],"complete outstanding work orders":["બાકી કાર્ય આદેશ પૂર્ણ કરો","మిగిలిన పని ఆదేశాలు పూర్తి చేయండి"],"prepare resolution evidence":["નિવારણ પુરાવા તૈયાર કરો","పరిష్కార ఆధారాలు సిద్ధం చేయండి"],"submit resolution for independent review":["સ્વતંત્ર સમીક્ષા માટે નિવારણ મોકલો","స్వతంత్ర సమీక్షకు పరిష్కారం సమర్పించండి"],"inspect and verify reported issue":["જણાવેલી સમસ્યાની તપાસ અને ચકાસણી","నివేదించిన సమస్యను తనిఖీ చేసి ధృవీకరించండి"],"review the approved grievance, verify the reported conditions using authorized procedures, record findings and provide evidence for independent resolution review.":["મંજૂર ફરિયાદ તપાસો, અધિકૃત પ્રક્રિયા વડે સ્થિતિ ચકાસો, તારણો નોંધો અને સ્વતંત્ર નિવારણ સમીક્ષા માટે પુરાવા આપો.","ఆమోదిత ఫిర్యాదును పరిశీలించి, అధికార విధానాలతో పరిస్థితిని ధృవీకరించండి, ఫలితాలు నమోదు చేసి స్వతంత్ర పరిష్కార సమీక్షకు ఆధారాలు ఇవ్వండి."],"validate category and required details":["શ્રેણી અને જરૂરી વિગતો તપાસો","వర్గం, అవసరమైన వివరాలను తనిఖీ చేయండి"],"check policy and protected-case constraints":["નીતિ અને સંરક્ષિત ફરિયાદ મર્યાદા તપાસો","విధానం, రక్షిత కేసు పరిమితులు తనిఖీ చేయండి"],"retrieve relevant synthetic historical evidence":["સંબંધિત કૃત્રિમ ઐતિહાસિક પુરાવા મેળવો","సంబంధిత కృత్రిమ చారిత్రక ఆధారాలు పొందండి"],"check source integrity":["સ્રોતની અખંડિતતા તપાસો","మూల సమగ్రత తనిఖీ చేయండి"],"evaluate sla risk":["સેવા મુદતનું જોખમ તપાસો","సేవా గడువు ప్రమాదాన్ని అంచనా వేయండి"],"prepare an advisory recommendation":["સલાહરૂપ સૂચન તૈયાર કરો","సలహా సూచన సిద్ధం చేయండి"],"not recorded":["નોંધાયેલ નથી","నమోదు కాలేదు"],"hide progress details":["પ્રગતિ વિગતો છુપાવો","పురోగతి వివరాలు దాచండి"],"gemini assessment returned":["Gemini મૂલ્યાંકન મળ્યું","Gemini అంచనా వచ్చింది"],"gemini unavailable — local evidence only":["Gemini ઉપલબ્ધ નથી — માત્ર સ્થાનિક પુરાવા","Gemini అందుబాటులో లేదు — స్థానిక ఆధారాలు మాత్రమే"],"recovery mode":["પુનઃપ્રાપ્તિ રીત","పునరుద్ధరణ విధానం"],"local":["સ્થાનિક","స్థానికం"],"durable":["સ્થાયી","స్థిరం"],"local fallback":["સ્થાનિક વૈકલ્પિક રીત","స్థానిక ప్రత్యామ్నాయం"],"request failed":["વિનંતી નિષ્ફળ","అభ్యర్థన విఫలమైంది"],"sign-in could not be completed. please sign in again.":["સાઇન ઇન પૂર્ણ થયું નથી. ફરી પ્રયાસ કરો.","ప్రవేశం పూర్తి కాలేదు. మళ్లీ ప్రవేశించండి."]});
Object.assign(catalog,{"not configured":["कॉन्फ़िगर नहीं किया गया","कॉन्फिगर केलेले नाही"],"invalid request":["अमान्य अनुरोध","अवैध विनंती"],"authentication failed":["प्रमाणीकरण विफल","प्रमाणीकरण अयशस्वी"],"model unavailable":["मॉडल अनुपलब्ध","मॉडेल अनुपलब्ध"],"quota exceeded":["अनुरोध सीमा पार","विनंती मर्यादा संपली"],"provider unavailable":["प्रदाता अनुपलब्ध","प्रदाता अनुपलब्ध"],"invalid response":["अमान्य उत्तर","अवैध प्रतिसाद"],"assessment failed":["मूल्यांकन विफल","मूल्यमापन अयशस्वी"]});
Object.assign(regionalCatalog,{"not configured":["ગોઠવેલું નથી","కాన్ఫిగర్ కాలేదు"],"invalid request":["અમાન્ય વિનંતી","చెల్లని అభ్యర్థన"],"authentication failed":["પ્રમાણીકરણ નિષ્ફળ","ధృవీకరణ విఫలమైంది"],"model unavailable":["મોડેલ ઉપલબ્ધ નથી","మోడల్ అందుబాటులో లేదు"],"quota exceeded":["વિનંતી મર્યાદા વટાવી","అభ్యర్థన పరిమితి మించింది"],"provider unavailable":["પ્રદાતા ઉપલબ્ધ નથી","ప్రదాత అందుబాటులో లేదు"],"invalid response":["અમાન્ય જવાબ","చెల్లని ప్రతిస్పందన"],"assessment failed":["મૂલ્યાંકન નિષ્ફળ","అంచనా విఫలమైంది"]});
Object.assign(catalog,{"What is JanSahayak AI?":["जनसहायक एआई क्या है?","जनसहायक एआय म्हणजे काय?"],"JanSahayak AI is a civic grievance management platform developed for HackFusion. It demonstrates registration, tracking, departmental coordination and resolution in one place.":["जनसहायक एआई HackFusion के लिए विकसित नागरिक शिकायत प्रबंधन मंच है। यह पंजीकरण, स्थिति, विभागीय समन्वय और समाधान एक ही स्थान पर प्रदर्शित करता है।","जनसहायक एआय हे HackFusion साठी विकसित नागरी तक्रार व्यवस्थापन व्यासपीठ आहे. नोंदणी, मागोवा, विभागीय समन्वय आणि निराकरण यांचे एकाच ठिकाणी प्रात्यक्षिक देते."],"Portal assistance":["पोर्टल सहायता","पोर्टल सहाय्य"],"For help using the portal, start with the frequently asked questions. For technical issues, contact the project team through your HackFusion coordinator. Include the page name and a description of the issue without sharing personal information or access tokens.":["पोर्टल के उपयोग में सहायता के लिए सामान्य प्रश्न देखें। तकनीकी समस्याओं के लिए HackFusion समन्वयक के माध्यम से परियोजना टीम से संपर्क करें। व्यक्तिगत जानकारी या एक्सेस टोकन साझा किए बिना पृष्ठ और समस्या का विवरण दें।","पोर्टल वापरण्यासाठी वारंवार विचारले जाणारे प्रश्न पहा. तांत्रिक अडचणींसाठी HackFusion समन्वयकाद्वारे प्रकल्प टीमशी संपर्क साधा. वैयक्तिक माहिती किंवा प्रवेश टोकन न देता पृष्ठाचे नाव आणि समस्येचे वर्णन द्या."],"Grievance assistance":["शिकायत सहायता","तक्रार सहाय्य"],"Use your citizen workspace to register a demonstration grievance, track its progress, respond to clarification requests and review the resolution.":["अपने नागरिक कार्यक्षेत्र में प्रदर्शन शिकायत दर्ज करें, उसकी प्रगति देखें, स्पष्टीकरण का उत्तर दें और समाधान की समीक्षा करें।","नागरिक कार्यक्षेत्रात प्रात्यक्षिक तक्रार नोंदवा, प्रगती पहा, स्पष्टीकरणाला उत्तर द्या आणि निराकरण तपासा."],"Civic grievance demonstration platform · Use fictional information only.":["नागरिक शिकायत प्रदर्शन मंच · केवल काल्पनिक जानकारी का उपयोग करें।","नागरी तक्रार प्रात्यक्षिक व्यासपीठ · फक्त काल्पनिक माहिती वापरा."],"JanSahayak AI demonstrates the complete grievance lifecycle within the HackFusion application. It is an independent project, not a government-authorized service. Historical analysis uses synthetic records.":["जनसहायक एआई HackFusion अनुप्रयोग में शिकायत के सभी चरणों का प्रदर्शन करता है। यह स्वतंत्र परियोजना है, सरकारी अधिकृत सेवा नहीं। ऐतिहासिक विश्लेषण कृत्रिम रिकॉर्ड पर आधारित है।","जनसहायक एआय HackFusion अनुप्रयोगात तक्रारीच्या सर्व टप्प्यांचे प्रात्यक्षिक देते. हा स्वतंत्र प्रकल्प आहे, शासनमान्य सेवा नाही. ऐतिहासिक विश्लेषण कृत्रिम नोंदींवर आधारित आहे."],"Use fictional demonstration information only. Account access is secured through the identity provider and role-based permissions. Do not enter confidential documents, identity numbers or passwords in grievance forms. AI recommendations are advisory and require human review.":["केवल काल्पनिक प्रदर्शन जानकारी का उपयोग करें। पहचान प्रदाता और भूमिका आधारित अनुमतियाँ खाते की सुरक्षा करती हैं। शिकायत फॉर्म में गोपनीय दस्तावेज, पहचान संख्या या पासवर्ड दर्ज न करें। एआई सुझाव सलाह मात्र हैं और मानवीय समीक्षा आवश्यक है।","फक्त काल्पनिक प्रात्यक्षिक माहिती वापरा. ओळख प्रदाता व भूमिकेनुसार परवानग्यांद्वारे खाते सुरक्षित आहे. तक्रार फॉर्ममध्ये गोपनीय कागदपत्रे, ओळख क्रमांक किंवा पासवर्ड नोंदवू नका. एआय सूचना सल्लारूप असून मानवी पुनरावलोकन आवश्यक आहे."]});
Object.assign(regionalCatalog,{"what is jansahayak ai?":["જનસહાયક એઆઈ શું છે?","జనసహాయక్ ఏఐ అంటే ఏమిటి?"],"jansahayak ai is a civic grievance management platform developed for hackfusion. it demonstrates registration, tracking, departmental coordination and resolution in one place.":["જનસહાયક એઆઈ HackFusion માટે વિકસાવેલું નાગરિક ફરિયાદ વ્યવસ્થાપન મંચ છે. તે નોંધણી, સ્થિતિ, વિભાગીય સમન્વય અને નિવારણ એક જ જગ્યાએ દર્શાવે છે.","జనసహాయక్ ఏఐ HackFusion కోసం రూపొందించిన పౌర ఫిర్యాదు నిర్వహణ వేదిక. నమోదు, స్థితి, శాఖల సమన్వయం, పరిష్కారాన్ని ఒకేచోట ప్రదర్శిస్తుంది."],"portal assistance":["પોર્ટલ સહાય","పోర్టల్ సహాయం"],"for help using the portal, start with the frequently asked questions. for technical issues, contact the project team through your hackfusion coordinator. include the page name and a description of the issue without sharing personal information or access tokens.":["પોર્ટલ વાપરવા સામાન્ય પ્રશ્નો જુઓ. તકનીકી સમસ્યા માટે HackFusion સંયોજક દ્વારા પ્રોજેક્ટ ટીમનો સંપર્ક કરો. અંગત માહિતી અથવા પ્રવેશ ટોકન આપ્યા વિના પાનાનું નામ અને સમસ્યા જણાવો.","పోర్టల్ సహాయం కోసం తరచుగా అడిగే ప్రశ్నలు చూడండి. సాంకేతిక సమస్యలకు HackFusion సమన్వయకర్త ద్వారా ప్రాజెక్టు బృందాన్ని సంప్రదించండి. వ్యక్తిగత సమాచారం లేదా టోకెన్లు ఇవ్వకుండా పేజీ పేరు, సమస్య వివరాలు ఇవ్వండి."],"grievance assistance":["ફરિયાદ સહાય","ఫిర్యాదు సహాయం"],"use your citizen workspace to register a demonstration grievance, track its progress, respond to clarification requests and review the resolution.":["નાગરિક કાર્યક્ષેત્રમાં પ્રદર્શન ફરિયાદ નોંધાવો, પ્રગતિ જુઓ, સ્પષ્ટતાનો જવાબ આપો અને નિવારણ તપાસો.","పౌర కార్యస్థలంలో ప్రదర్శన ఫిర్యాదును నమోదు చేసి పురోగతి చూడండి, వివరణ అభ్యర్థనలకు స్పందించండి, పరిష్కారాన్ని పరిశీలించండి."],"civic grievance demonstration platform · use fictional information only.":["નાગરિક ફરિયાદ પ્રદર્શન મંચ · માત્ર કલ્પિત માહિતી વાપરો.","పౌర ఫిర్యాదు ప్రదర్శన వేదిక · కల్పిత సమాచారం మాత్రమే వాడండి."],"jansahayak ai demonstrates the complete grievance lifecycle within the hackfusion application. it is an independent project, not a government-authorized service. historical analysis uses synthetic records.":["જનસહાયક એઆઈ HackFusion એપ્લિકેશનમાં ફરિયાદના બધા તબક્કા દર્શાવે છે. આ સ્વતંત્ર પ્રોજેક્ટ છે, સરકાર અધિકૃત સેવા નથી. ઐતિહાસિક વિશ્લેષણ કૃત્રિમ નોંધો વાપરે છે.","జనసహాయక్ ఏఐ HackFusion అనువర్తనంలో ఫిర్యాదు పూర్తి జీవితచక్రాన్ని ప్రదర్శిస్తుంది. ఇది స్వతంత్ర ప్రాజెక్టు, ప్రభుత్వ అధీకృత సేవ కాదు. చారిత్రక విశ్లేషణ కృత్రిమ రికార్డులను ఉపయోగిస్తుంది."],"use fictional demonstration information only. account access is secured through the identity provider and role-based permissions. do not enter confidential documents, identity numbers or passwords in grievance forms. ai recommendations are advisory and require human review.":["માત્ર કલ્પિત પ્રદર્શન માહિતી વાપરો. ઓળખ પ્રદાતા અને ભૂમિકા આધારિત પરવાનગી ખાતાને સુરક્ષિત કરે છે. ફરિયાદ ફોર્મમાં ગોપનીય દસ્તાવેજ, ઓળખ નંબર કે પાસવર્ડ ન નાખો. એઆઈ સૂચનો સલાહરૂપ છે અને માનવીય સમીક્ષા જરૂરી છે.","కల్పిత ప్రదర్శన సమాచారం మాత్రమే వాడండి. గుర్తింపు ప్రదాత, పాత్ర ఆధారిత అనుమతులు ఖాతాను రక్షిస్తాయి. ఫిర్యాదు ఫారంలో రహస్య పత్రాలు, గుర్తింపు సంఖ్యలు లేదా పాస్‌వర్డ్‌లు నమోదు చేయవద్దు. ఏఐ సూచనలు సలహా మాత్రమే; మానవ సమీక్ష అవసరం."]});
const normalizedCatalog=Object.fromEntries(Object.entries(catalog).map(([key,value])=>[key.toLowerCase(),value]));
export function tr(lang:string,key:string):string{if(lang==='gu'||lang==='te')return regionalCatalog[key.toLowerCase()]?.[lang==='gu'?0:1]??key;if(lang!=='hi'&&lang!=='mr')return key;return (catalog[key]||normalizedCatalog[key.toLowerCase()])?.[lang==='hi'?0:1]??key}
