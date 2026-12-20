<!--
NeuroScan AI chatbot knowledge base.
Each article starts with a "=== slug | category | title" line, then "source: <name> | <url>",
then the body. Ingest with: .venv/Scripts/python scripts/ingest_kb.py
Content is paraphrased from the cited authoritative sources for educational use.
-->

=== what-is-alzheimers | disease | What is Alzheimer's disease?
source: WHO — Dementia fact sheet | https://www.who.int/news-room/fact-sheets/detail/dementia

Alzheimer's disease is a progressive brain disorder that slowly destroys memory and thinking skills and, eventually, the ability to carry out simple daily tasks. It is the most common cause of dementia — the World Health Organization estimates that it may contribute to 60–70% of dementia cases.

Dementia is not a single disease but a syndrome: a decline in memory, thinking, behaviour and the ability to perform everyday activities that is greater than expected from normal ageing. WHO reports that around 57 million people worldwide were living with dementia in 2021, with nearly 10 million new cases every year.

In Alzheimer's disease, abnormal deposits of two proteins build up in the brain: amyloid-beta forms plaques between nerve cells, and tau forms tangles inside them. Nerve cells lose their connections and die, and brain tissue shrinks (atrophy). The damage usually starts in memory-related regions such as the hippocampus and spreads over years.

Alzheimer's disease is not a normal part of ageing, although age is the biggest risk factor. Symptoms usually appear after age 65; earlier-onset forms are less common. There is no cure yet, but treatment, support and planning help people live well for longer.

=== warning-signs | disease | Normal ageing vs. early warning signs
source: Alzheimer's Association — 10 Early Signs and Symptoms | https://www.alz.org/alzheimers-dementia/10_signs

Occasional forgetfulness is common with age — for example, sometimes forgetting a name and remembering it later. Alzheimer's-related changes are different because they disrupt daily life and get worse over time.

Common early warning signs: memory loss that disrupts daily life (repeating questions, relying heavily on reminders); difficulty planning or solving problems such as managing bills; trouble completing familiar tasks; confusion about time or place; trouble understanding visual images and judging distance; new problems finding words; misplacing things and being unable to retrace steps; poor judgement, for example with money; withdrawal from work or social activities; and changes in mood or personality such as suspicion, depression or anxiety.

Having one of these signs does not mean someone has Alzheimer's disease. Many conditions — vitamin B12 deficiency, thyroid problems, depression, sleep problems, medication side effects — cause similar symptoms and are treatable. Anyone who notices such changes should see a doctor for a proper assessment.

=== stages-of-alzheimers | stages | Stages of Alzheimer's disease
source: National Institute on Aging — What Are the Signs of Alzheimer's Disease? | https://www.nia.nih.gov/health/alzheimers-symptoms-and-diagnosis/what-are-signs-alzheimers-disease

Alzheimer's disease progresses gradually and at different speeds in different people.

Preclinical stage: amyloid and tau changes may begin 10 or more years before symptoms; people feel and function normally.

Mild cognitive impairment (MCI): noticeable memory or thinking problems greater than expected for age, but people still live independently. Not everyone with MCI develops Alzheimer's disease.

Mild Alzheimer's disease: memory loss worsens and other problems appear — getting lost, repeating questions, taking longer with tasks, trouble with money, mood and personality changes. Diagnosis is often made at this stage.

Moderate Alzheimer's disease: damage spreads to areas controlling language, reasoning and conscious thought. Confusion increases, people may not recognise family, struggle with multistep tasks such as dressing, and may become restless or agitated.

Severe Alzheimer's disease: people cannot communicate meaningfully and depend completely on others for care.

NeuroScan AI's four categories come from the Clinical Dementia Rating used in the OASIS research dataset: Non-Demented (CDR 0), Very Mild Dementia (CDR 0.5), Mild Dementia (CDR 1) and Moderate Dementia (CDR 2). They are research labels, not a doctor's clinical staging.

=== cdr-and-mmse | diagnosis | CDR and MMSE — scores doctors use
source: Knight ADRC — Clinical Dementia Rating (Morris, 1993) | https://knightadrc.wustl.edu/professionals-clinicians/cdr-dementia-staging-instrument/

The Clinical Dementia Rating (CDR) is an interview-based scale for staging dementia. A clinician rates six areas: memory, orientation, judgement and problem solving, community affairs, home and hobbies, and personal care. The global CDR is 0 = no dementia, 0.5 = questionable or very mild dementia, 1 = mild, 2 = moderate, 3 = severe. The OASIS dataset used to train NeuroScan AI labels each person by CDR, which is why the app's four classes map to CDR 0, 0.5, 1 and 2.

The Mini-Mental State Examination (MMSE) is a 30-point questionnaire testing orientation, attention, memory, language and visual-spatial skills; higher is better. Rough guides often used: 24–30 frequently within the normal range, about 18–23 mild impairment, about 10–17 moderate, below 10 severe. Scores depend on education, language, hearing and vision, so doctors interpret them in context.

Neither score — nor an AI prediction from one MRI slice — is a diagnosis on its own. Doctors combine history, examination, cognitive tests, blood tests and imaging.

=== mri-in-alzheimers | mri | What MRI shows in Alzheimer's disease
source: Radiopaedia — Alzheimer disease | https://radiopaedia.org/articles/alzheimer-disease-1

Magnetic resonance imaging (MRI) uses a strong magnetic field and radio waves — no X-rays — to make detailed pictures of brain structure. When someone has memory problems, MRI has two roles.

First, it helps rule out other causes such as stroke, small-vessel disease, tumours, bleeding (subdural haematoma) or normal-pressure hydrocephalus.

Second, it can show atrophy patterns that support Alzheimer's disease: shrinkage of the hippocampus and medial temporal lobes (often the earliest, most characteristic finding, graded by radiologists on the 0–4 Medial Temporal lobe Atrophy (Scheltens) scale); widened sulci reflecting cortical thinning, often in the temporal and parietal lobes and precuneus; and enlarged ventricles as surrounding tissue shrinks.

Some atrophy happens with normal ageing and early Alzheimer's disease can look normal on MRI, so findings are always interpreted with the clinical picture. PET scans, spinal-fluid tests and newer blood tests can detect the amyloid and tau proteins themselves.

=== how-diagnosis-works | diagnosis | How Alzheimer's disease is diagnosed
source: National Institute on Aging — How Is Alzheimer's Disease Diagnosed? | https://www.nia.nih.gov/health/alzheimers-symptoms-and-diagnosis/how-alzheimers-disease-diagnosed

There is no single test. Doctors — often a neurologist, psychiatrist or geriatrician — take a medical history and talk with the person and family; perform cognitive tests (MMSE, MoCA or detailed neuropsychological testing); do a physical and neurological examination; order blood tests to exclude causes such as thyroid disease or vitamin B12 deficiency; request brain imaging (MRI or CT) to look for atrophy and rule out strokes or tumours; and in some cases use biomarker tests — amyloid or tau PET, cerebrospinal fluid tests, or newer blood tests.

An early, accurate diagnosis helps people access treatment, plan ahead, join research studies and make changes that support brain health. AI tools such as NeuroScan AI are research aids that can highlight patterns in an image; a qualified doctor must make any diagnosis.

=== risk-factors | risk | Risk factors and prevention
source: Livingston et al. (2024) Lancet Commission on dementia prevention | https://doi.org/10.1016/S0140-6736(24)01296-0

Some risk factors cannot be changed: increasing age, family history and genes — notably the APOE e4 variant, which raises risk but does not mean someone will definitely develop the disease. Rare inherited mutations cause early-onset forms.

The 2024 Lancet Commission estimated that about 45% of dementia cases worldwide might be prevented or delayed by addressing 14 modifiable risk factors: less education early in life; hearing loss, high LDL cholesterol, depression, traumatic brain injury, physical inactivity, diabetes, smoking, high blood pressure, obesity and excessive alcohol in midlife; and social isolation, air pollution and untreated vision loss later in life.

Brain-healthy steps: stay physically active, control blood pressure, blood sugar and cholesterol, avoid smoking, limit alcohol, use hearing aids when needed, get eyes checked, prevent head injuries and falls, stay socially and mentally active, and seek help for depression. These lower risk on average but cannot guarantee prevention.

=== treatments-overview | care | Treatment options (general information)
source: National Institute on Aging — How Is Alzheimer's Disease Treated? | https://www.nia.nih.gov/health/alzheimers-treatment/how-alzheimers-disease-treated

There is no cure yet, but treatment can help. All medicines must be prescribed and monitored by a doctor; this assistant cannot recommend, start, stop or dose any medication.

Symptomatic medicines such as cholinesterase inhibitors (donepezil, rivastigmine, galantamine) and memantine can help memory and thinking symptoms for a time in some people.

Anti-amyloid antibody treatments (such as lecanemab and donanemab) are approved in some countries for mild cognitive impairment or mild dementia due to Alzheimer's disease with confirmed amyloid. They modestly slow decline, need regular infusions and MRI monitoring, and can cause brain swelling or small bleeds (ARIA). Specialists decide eligibility.

Non-drug care matters just as much: treating hearing and vision problems, physical activity, cognitive stimulation, good sleep, treating depression and anxiety, a structured routine and support for caregivers. Agitation is often best handled by first looking for triggers such as pain, infection, noise or unmet needs.

=== caregiving-tips | care | Caring for someone with Alzheimer's disease
source: National Institute on Aging — Alzheimer's Caregiving Tips | https://www.nia.nih.gov/health/alzheimers-caregiving/alzheimers-caregiving-tips

Helpful approaches for caregivers: keep a simple, predictable routine and a calm environment; communicate clearly with one idea at a time, short sentences, eye contact and patience; avoid arguing about facts and respond to the feeling behind what is said; break tasks into small steps and allow extra time, letting the person do what they safely can; make the home safe with good lighting, no trip hazards, locked-away medicines and, if wandering is a risk, door alarms; organise important papers and plan legal and financial matters early while the person can take part.

Sudden worsening of confusion or behaviour can be caused by infection, pain, dehydration or medicine side effects and needs medical attention. Caregivers are at risk of stress, exhaustion and depression — accept help, take regular breaks and consider joining a support group.

=== support-india | support | Getting help and support in India
source: Alzheimer's and Related Disorders Society of India (ARDSI) | https://ardsi.org/

Start with a family physician, who can refer to a neurologist, psychiatrist or geriatric or memory clinic; many government medical colleges and large hospitals run memory clinics.

ARDSI (Alzheimer's and Related Disorders Society of India) is a national non-profit with city chapters offering information, day care, caregiver training and support groups (https://ardsi.org/).

Tele-MANAS, the Government of India's free 24×7 mental health helpline, offers counselling for patients and caregivers: dial 14416 or 1-800-891-4416.

In an emergency — sudden confusion with fever, a fall with head injury, stroke signs such as face drooping, arm weakness or speech difficulty, or risk of harm — call 112 immediately or go to the nearest emergency department.

=== about-neuroscan | app | About NeuroScan AI
source: NeuroScan AI project repository | https://github.com/jahnavi7222/neuroscan-ai

NeuroScan AI is an academic B.Tech AI & DS major project from CVR College of Engineering, "Optimized Artificial Intelligence Model for Alzheimer's Disease Prediction Using MRI". It analyses one axial brain MRI slice and predicts one of four research categories: Non-Demented, Very Mild Dementia, Mild Dementia or Moderate Dementia.

The analysis has eight stages: upload; input validation (rejecting photos or documents); preprocessing (grayscale, brain-region crop, CLAHE contrast enhancement, resizing to 224×224); feature extraction; classification by two deep-learning models (ResNet18, a convolutional network, and Swin-Tiny, a vision transformer); a calibrated ensemble; Grad-CAM heatmaps showing which regions influenced the prediction; and a report.

Doctors review each AI result, may agree or override it, add findings and a recommendation, and finalize the report. Patients see reports only after a doctor finalizes them. NeuroScan AI is not a medical device and does not provide a diagnosis.

=== reading-your-report | app | How to read your NeuroScan AI report
source: NeuroScan AI project repository | https://github.com/jahnavi7222/neuroscan-ai

A finalized report contains: the doctor's final classification — the category your doctor chose after reviewing the scan and AI output, which takes precedence over the AI; the AI prediction with calibrated confidence (for example 82%), meaning the percentage was adjusted to better reflect how often the model is right, though it is still an estimate from one image slice; per-model probabilities for ResNet18 and Swin-Tiny — if they disagree or confidence is low the result is flagged "uncertain"; Grad-CAM heatmaps showing which areas influenced the model; and the findings and recommendation written by your doctor.

The four categories come from a research rating scale (CDR 0 / 0.5 / 1 / 2). An AI category such as "Very Mild Dementia" is not a diagnosis. Please discuss the report and next steps — such as cognitive testing or follow-up imaging — with your doctor.

=== gradcam-explained | model | What the Grad-CAM heatmap means
source: Selvaraju et al. (2017) Grad-CAM, ICCV | https://doi.org/10.1109/ICCV.2017.74

Grad-CAM (Gradient-weighted Class Activation Mapping) is an explainability method that produces a heatmap of the image regions that most influenced the model's prediction. In NeuroScan AI, warmer, more opaque orange-red areas had more influence; transparent areas had little.

It explains the model, not the brain: a highlighted area is where the model "looked", not a confirmed abnormality. Alzheimer's-related atrophy is expected around the hippocampus and medial temporal lobes, the ventricles and the cortex; heatmaps focused there suggest the model uses plausible evidence, while focus on the image edge or background calls for extra caution. Heatmaps are coarse (a 7×7 feature grid, smoothed), so they indicate general regions, not precise structures. Different explanation methods can highlight different regions, so research recommends evaluating explanations alongside accuracy. NeuroScan AI shows heatmaps for each model and for the ensemble so doctors can compare them.

=== model-limitations | model | Limitations of the AI model
source: NeuroScan AI project repository | https://github.com/jahnavi7222/neuroscan-ai

Important limitations: the model analyses one 2D axial slice, not a full 3D MRI, and no clinical information. It was trained on OASIS-1-derived research data, mostly older adults from one research centre in the USA; scanners, protocols and populations differ elsewhere, so accuracy on other images — including scans from Indian hospitals — is unknown. The Moderate Dementia category has very few people in the training data, so its predictions are least reliable. Very Mild and Non-Demented brains can look very similar on a single slice. The input check rejects obvious non-MRI images but cannot guarantee an image is a suitable axial brain MRI. Calibrated confidence still allows confident wrong answers. The system has not been clinically validated and is not an approved medical device, so every result must be reviewed by a qualified doctor.

=== dataset-oasis | model | The training data (OASIS-1)
source: Marcus et al. (2007) OASIS cross-sectional MRI data, J. Cognitive Neuroscience | https://doi.org/10.1162/jocn.2007.19.9.1498

NeuroScan AI is trained on axial slices derived from OASIS-1, a public cross-sectional MRI dataset of 416 people aged 18 to 96, including older adults with and without very mild to moderate Alzheimer's disease, each rated with the Clinical Dementia Rating.

To evaluate honestly, data are split by person: every slice of one person goes into exactly one of the training, validation or test sets, so the model is never tested on someone it has seen. Splitting by image instead can inflate accuracy because neighbouring slices of the same brain look almost identical. OASIS data are for non-commercial academic research and are not redistributed by this project.

=== how-models-work | model | How the two AI models work
source: Liu et al. (2021) Swin Transformer, ICCV | https://doi.org/10.1109/ICCV48922.2021.00986

Both models were pre-trained on millions of everyday images (ImageNet) and fine-tuned on brain MRI slices.

ResNet18 is an 18-layer convolutional neural network with skip connections that make deep networks easier to train. Convolutions capture local patterns such as texture and edges — for example ventricle shape or cortical folds. With a four-class output it has about 11.2 million parameters and runs in tens of milliseconds on a CPU.

Swin-Tiny is a vision transformer that splits the image into 4×4-pixel patches and applies self-attention inside shifted 7×7 windows, building a hierarchy that captures longer-range relationships. It has about 28 million parameters.

Each model's output is calibrated with temperature scaling, then the two are averaged with weights chosen on validation data. If the models disagree or confidence is low, the result is flagged uncertain for specialist review.

=== privacy-and-safety | privacy | Privacy and safety
source: NeuroScan AI project repository | https://github.com/jahnavi7222/neuroscan-ai

Demo uploads on "Try the model" are analysed in memory and never stored. Patient records, scans and reports are protected by database security rules: patients see only their own records and only reports a doctor has finalized; doctors see only their assigned patients. Files are kept in private storage and shared through links that expire within five minutes. In the assistant, names, phone numbers, e-mail addresses and ID numbers are removed before a question is sent to the free AI language service, and only the category and confidence of your own finalized report are shared — never your name or record. The public demo uses synthetic patients only; please do not upload real patient data.

=== assistant-limits | app | What the assistant can and cannot do
source: NeuroScan AI project repository | https://github.com/jahnavi7222/neuroscan-ai

The NeuroScan Assistant answers general questions about Alzheimer's disease, brain MRI, caregiving and this app using a curated knowledge base with sources. It cannot diagnose anyone, cannot say whether you have Alzheimer's disease, and cannot recommend, start, stop or adjust medicines or doses — please consult a neurologist, psychiatrist or physician for those. If someone is in danger, has sudden confusion with fever, a fall with head injury, or stroke signs, call 112 immediately.
