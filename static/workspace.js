
document.addEventListener("DOMContentLoaded", function () {

    // ==========================================
    // 1. GLOBAL DIGITAL TWIN VARIABLES
    // ==========================================

    let renderer3D = null;
    let scene3D = null;
    let camera3D = null;
    let body3D = null;
    let animationFrame3D = null;
    let resizeObserver3D = null;
    let resizeHandler3D = null;
    let threeJSReady = false;
    let pendingPatient = null;
    let twinOverlay = null;
    let renderPatientTwin = null;
    let heartAnimationFrame = null;

    let currentPatient = null;

    window.mediSensePatient = null;

    window.mediSenseVitals = {
        heartRate: null,
        oxygen: null,
        temperature: null
    };


    // ==========================================
    // 2. HELPER FUNCTIONS
    // ==========================================

    function escapeHTML(value) {

        return String(value).replace(/[&<>"']/g, function (character) {

            const entities = {
                "&": "&amp;",
                "<": "&lt;",
                ">": "&gt;",
                '"': "&quot;",
                "'": "&#039;"
            };

            return entities[character];

        });

    }


    function formatAIText(value) {

        return escapeHTML(value)
            .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
            .replace(/\n/g, "<br>");

    }


    function showMessage(element, message) {

        if (element) {
            element.textContent = message;
        }

    }


    // ==========================================
    // 3. DIGITAL PATIENT TWIN - PROFILE & BMI
    // ==========================================

    const patientForm = document.getElementById("patientForm");
    const profileResult = document.getElementById("profileResult");

    const patientAge = document.getElementById("patientAge");
    const patientHeight = document.getElementById("patientHeight");
    const patientWeight = document.getElementById("patientWeight");
    const patientGender = document.getElementById("patientGender");

    const bmiValue = document.getElementById("bmiValue");
    const bmiStatus = document.getElementById("bmiStatus");


    function calculateBMI(height, weight) {

        const heightMeters = height / 100;

        return weight / (heightMeters * heightMeters);

    }


    function getBMICategory(bmi, age) {

        if (age < 18) {
            return "Adult BMI categories do not apply to children and teenagers.";
        }

        if (bmi < 18.5) {
            return "Below the standard adult BMI range";
        }

        if (bmi < 25) {
            return "Within the standard adult BMI range";
        }

        if (bmi < 30) {
            return "Above the standard adult BMI range";
        }

        return "In the higher adult BMI range";

    }


    function getPatientFromInputs() {

        if (
            !patientAge ||
            !patientHeight ||
            !patientWeight ||
            !patientGender
        ) {
            return null;
        }

        const age = Number(patientAge.value);
        const height = Number(patientHeight.value);
        const weight = Number(patientWeight.value);
        const gender = patientGender.value;

        if (
            !patientAge.value.trim() ||
            !patientHeight.value.trim() ||
            !patientWeight.value.trim() ||
            !gender
        ) {
            return null;
        }

        if (
            !Number.isFinite(age) ||
            !Number.isFinite(height) ||
            !Number.isFinite(weight)
        ) {
            return null;
        }

        if (
            age < 1 || age > 120 ||
            height < 50 || height > 250 ||
            weight < 2 || weight > 400
        ) {
            return null;
        }

        const bmi = calculateBMI(height, weight);

        return {
            age: age,
            height: height,
            weight: weight,
            gender: gender,
            bmi: Number(bmi.toFixed(1))
        };

    }


    function updatePatientProfile(patient, showConfirmation) {

        if (!patient) return;

        currentPatient = patient;
        window.mediSensePatient = patient;

        const bmi = patient.bmi;
        const category = getBMICategory(bmi, patient.age);

        if (bmiValue) {
            bmiValue.textContent = bmi.toFixed(1);
        }

        if (bmiStatus) {
            bmiStatus.textContent = category;
        }

        pendingPatient = patient;

        if (threeJSReady && typeof renderPatientTwin === "function") {
            renderPatientTwin(patient);
        }

        if (showConfirmation && profileResult) {

            profileResult.innerHTML = `
                <strong>✓ Digital Patient Profile Updated</strong><br>
                Age: ${patient.age} years<br>
                Gender: ${escapeHTML(patient.gender)}<br>
                Height: ${patient.height} cm<br>
                Weight: ${patient.weight} kg<br>
                BMI: ${patient.bmi.toFixed(1)}<br>
                Category: ${escapeHTML(category)}
                <br><br>
                <small>
                    Your Digital Patient Twin has been updated.
                    BMI is a screening measure, not a diagnosis.
                </small>
            `;

        }

    }


    if (patientForm) {

        patientForm.addEventListener("submit", function (event) {

            event.preventDefault();

            const patient = getPatientFromInputs();

            if (!patient) {

                showMessage(
                    profileResult,
                    "Please enter valid age, height, weight and gender."
                );

                return;

            }

            updatePatientProfile(patient, true);

        });

    }


    // ==========================================
    // 4. LIVE PROFILE INPUT UPDATES
    // ==========================================

    function handleProfileInput() {

        const patient = getPatientFromInputs();

        if (!patient) return;

        updatePatientProfile(patient, false);

        if (profileResult) {

            profileResult.innerHTML = `
                <strong>✓ Digital Twin Updated</strong><br>
                Your model is reflecting your latest profile details.
                <br>
                <small>
                    BMI: ${patient.bmi.toFixed(1)}
                    · ${escapeHTML(patient.gender)} model
                </small>
            `;

        }

    }


    [
        patientAge,
        patientHeight,
        patientWeight
    ].forEach(function (input) {

        if (input) {

            input.addEventListener("change", handleProfileInput);

        }

    });


    if (patientGender) {

        patientGender.addEventListener("change", handleProfileInput);

    }


    // ==========================================
    // 5. MANUAL HEALTH READINGS
    // ==========================================

    const vitalsForm = document.getElementById("vitalsForm");

    const heartRateInput = document.getElementById("heartRateInput");
    const oxygenInput = document.getElementById("oxygenInput");
    const temperatureInput = document.getElementById("temperatureInput");

    const heartRate = document.getElementById("heartRate");
    const oxygen = document.getElementById("oxygen");
    const temperature = document.getElementById("temperature");

    const heartRateStatus = document.getElementById("heartRateStatus");
    const oxygenStatus = document.getElementById("oxygenStatus");
    const temperatureStatus = document.getElementById("temperatureStatus");

    const vitalsResult = document.getElementById("vitalsResult");


    function updateTwinReadings() {

        const vitals = window.mediSenseVitals;

        const heart = document.getElementById("twinHeartValue");
        const spo2 = document.getElementById("twinOxygenValue");
        const temp = document.getElementById("twinTemperatureValue");
        const bmi = document.getElementById("twinBMIValue");

        if (heart) {

            heart.textContent =
                vitals.heartRate !== null
                    ? vitals.heartRate + " BPM"
                    : "-- BPM";

        }

        if (spo2) {

            spo2.textContent =
                vitals.oxygen !== null
                    ? vitals.oxygen + "%"
                    : "-- %";

        }

        if (temp) {

            temp.textContent =
                vitals.temperature !== null
                    ? vitals.temperature.toFixed(1) + " °C"
                    : "-- °C";

        }

        if (bmi) {

            bmi.textContent =
                currentPatient
                    ? currentPatient.bmi.toFixed(1)
                    : "--";

        }

    }


    function updateVitalCards() {

        const vitals = window.mediSenseVitals;

        if (heartRate) {

            heartRate.innerHTML =
                vitals.heartRate !== null
                    ? `${vitals.heartRate} <small>BPM</small>`
                    : `-- <small>BPM</small>`;

        }

        if (oxygen) {

            oxygen.innerHTML =
                vitals.oxygen !== null
                    ? `${vitals.oxygen} <small>%</small>`
                    : `-- <small>%</small>`;

        }

        if (temperature) {

            temperature.innerHTML =
                vitals.temperature !== null
                    ? `${vitals.temperature.toFixed(1)} <small>°C</small>`
                    : `-- <small>°C</small>`;

        }

        updateTwinReadings();

    }


    if (vitalsForm) {

        vitalsForm.addEventListener("submit", function (event) {

            event.preventDefault();

            if (
                !heartRateInput ||
                !oxygenInput ||
                !temperatureInput
            ) {

                showMessage(
                    vitalsResult,
                    "Health reading input fields are missing."
                );

                return;

            }

            const hasHeart = heartRateInput.value.trim() !== "";
            const hasOxygen = oxygenInput.value.trim() !== "";
            const hasTemperature = temperatureInput.value.trim() !== "";

            const heart = Number(heartRateInput.value);
            const spo2 = Number(oxygenInput.value);
            const temp = Number(temperatureInput.value);

            if (!hasHeart && !hasOxygen && !hasTemperature) {

                showMessage(
                    vitalsResult,
                    "Please enter at least one measured health reading."
                );

                return;

            }

            if (
                (hasHeart && (!Number.isFinite(heart) || heart < 20 || heart > 250)) ||
                (hasOxygen && (!Number.isFinite(spo2) || spo2 < 50 || spo2 > 100)) ||
                (hasTemperature && (!Number.isFinite(temp) || temp < 30 || temp > 45))
            ) {

                showMessage(
                    vitalsResult,
                    "Please check your readings and enter valid values."
                );

                return;

            }

            if (hasHeart) {

                window.mediSenseVitals.heartRate = heart;

                showMessage(
                    heartRateStatus,
                    "Manually entered reading"
                );

            }

            if (hasOxygen) {

                window.mediSenseVitals.oxygen = spo2;

                showMessage(
                    oxygenStatus,
                    "Manually entered reading"
                );

            }

            if (hasTemperature) {

                window.mediSenseVitals.temperature = temp;

                showMessage(
                    temperatureStatus,
                    "Manually entered reading"
                );

            }

            updateVitalCards();

            showMessage(
                vitalsResult,
                "✓ Manual health readings updated on your Digital Patient Twin."
            );

        });

    }


    // ==========================================
    // 6. THREE.JS INITIALIZATION
    // ==========================================

    function initialize3D() {

        const container = document.getElementById("body3D");

        if (!container) {
            console.error("3D container #body3D not found.");
            return;
        }

        const placeholder = container.querySelector(".body-placeholder");
        const modelStatus = document.getElementById("modelStatus");


        function showModelStatus(message) {

            if (modelStatus) {
                modelStatus.textContent = message;
            }

        }


        function waitForThreeJS() {

            if (window.THREE) {

                threeJSReady = true;

                showModelStatus(
                    "Enter your profile to generate your Digital Twin."
                );

                if (
                    pendingPatient &&
                    typeof renderPatientTwin === "function"
                ) {

                    renderPatientTwin(pendingPatient);

                }

                return;

            }

            let attempts = Number(container.dataset.threeAttempts || 0);

            attempts++;

            container.dataset.threeAttempts = attempts;

            if (attempts < 40) {

                setTimeout(waitForThreeJS, 250);

            } else {

                showModelStatus(
                    "3D library unavailable. Check your internet connection."
                );

                console.error("Three.js library unavailable.");

            }

        }


        // ==========================================
        // 7. CREATE 3D SCENE
        // ==========================================

        function setupScene() {

            if (renderer3D) return;

            const THREE = window.THREE;

            const width = Math.max(container.clientWidth, 320);
            const height = Math.max(container.clientHeight, 420);

            scene3D = new THREE.Scene();

            camera3D = new THREE.PerspectiveCamera(
                42,
                width / height,
                0.1,
                100
            );

            camera3D.position.set(0, 0, 9.5);
            camera3D.lookAt(0, 0, 0);

            renderer3D = new THREE.WebGLRenderer({

                antialias: true,
                alpha: true,
                powerPreference: "high-performance"

            });

            renderer3D.setPixelRatio(
                Math.min(window.devicePixelRatio || 1, 2)
            );

            renderer3D.setSize(width, height);

            renderer3D.outputColorSpace = THREE.SRGBColorSpace;

            renderer3D.domElement.style.width = "100%";
            renderer3D.domElement.style.height = "100%";
            renderer3D.domElement.style.display = "block";

            container.appendChild(renderer3D.domElement);


            // Lighting

            scene3D.add(
                new THREE.AmbientLight(0x9bdfff, 1.8)
            );

            const mainLight = new THREE.DirectionalLight(
                0x53eaff,
                3
            );

            mainLight.position.set(3, 5, 6);
            scene3D.add(mainLight);

            const blueLight = new THREE.PointLight(
                0x126eff,
                4,
                15
            );

            blueLight.position.set(-4, 1, 3);
            scene3D.add(blueLight);

            const backLight = new THREE.PointLight(
                0x00eaff,
                3,
                15
            );

            backLight.position.set(0, 3, -4);
            scene3D.add(backLight);


            // Main body group

            body3D = new THREE.Group();
            scene3D.add(body3D);


            // Continuous animation

            const clock = new THREE.Clock();

            function animate() {

                animationFrame3D = requestAnimationFrame(animate);

                const elapsed = clock.getElapsedTime();

                if (body3D && body3D.children.length > 0) {

                    body3D.rotation.y += 0.003;

                    body3D.position.y =
                        Math.sin(elapsed * 0.8) * 0.025;

                }

                if (renderer3D && scene3D && camera3D) {
                    renderer3D.render(scene3D, camera3D);
                }

            }

            animate();


            // Responsive resize

            function resizeModel() {

                if (!renderer3D || !container.clientWidth) {
                    return;
                }

                const newWidth = container.clientWidth;

                const newHeight = Math.max(
                    container.clientHeight,
                    300
                );

                camera3D.aspect = newWidth / newHeight;
                camera3D.updateProjectionMatrix();

                renderer3D.setSize(
                    newWidth,
                    newHeight
                );

            }


            if (window.ResizeObserver) {

                resizeObserver3D = new ResizeObserver(resizeModel);

                resizeObserver3D.observe(container);

            } else {

                resizeHandler3D = resizeModel;

                window.addEventListener("resize", resizeHandler3D);

            }

        }


        // ==========================================
        // 8. BODY GEOMETRY AND DIGITAL TWIN
        // ==========================================

        renderPatientTwin = function (patient) {

            const THREE = window.THREE;

            if (!threeJSReady || !THREE) {

                pendingPatient = patient;
                return;

            }

            if (!patient) return;

            try {

                setupScene();

                // Stop previous heart animation

                if (heartAnimationFrame) {

                    cancelAnimationFrame(heartAnimationFrame);
                    heartAnimationFrame = null;

                }


                // Remove previous model

                if (body3D) {

                    scene3D.remove(body3D);

                    body3D.traverse(function (object) {

                        if (object.geometry) {
                            object.geometry.dispose();
                        }

                        if (object.material) {

                            if (Array.isArray(object.material)) {

                                object.material.forEach(function (material) {
                                    material.dispose();
                                });

                            } else {

                                object.material.dispose();

                            }

                        }

                    });

                }


                body3D = new THREE.Group();
                scene3D.add(body3D);


                // ==========================================
                // MATERIALS
                // ==========================================

                const skinMaterial = new THREE.MeshPhysicalMaterial({

                    color: 0x39d9ff,
                    emissive: 0x063e70,
                    emissiveIntensity: 0.65,
                    metalness: 0.3,
                    roughness: 0.3,
                    transparent: true,
                    opacity: 0.78,
                    clearcoat: 1

                });


                const jointMaterial = new THREE.MeshStandardMaterial({

                    color: 0x7cf3ff,
                    emissive: 0x087da8,
                    emissiveIntensity: 0.9,
                    metalness: 0.4,
                    roughness: 0.25

                });


                const heartMaterial = new THREE.MeshStandardMaterial({

                    color: 0xff466f,
                    emissive: 0xff174d,
                    emissiveIntensity: 2

                });


                const organMaterial = new THREE.MeshStandardMaterial({

                    color: 0x16bfff,
                    emissive: 0x064d9a,
                    emissiveIntensity: 0.7,
                    transparent: true,
                    opacity: 0.72

                });


                // ==========================================
                // GEOMETRY HELPERS
                // ==========================================

                function addSphere(
                    x, y, z,
                    sx, sy, sz,
                    material = skinMaterial
                ) {

                    const geometry = new THREE.SphereGeometry(
                        1,
                        32,
                        32
                    );

                    const mesh = new THREE.Mesh(
                        geometry,
                        material
                    );

                    mesh.position.set(x, y, z);
                    mesh.scale.set(sx, sy, sz);

                    body3D.add(mesh);

                    return mesh;

                }


                function addCylinder(
                    x1, y1, z1,
                    x2, y2, z2,
                    radius,
                    material = skinMaterial
                ) {

                    const start = new THREE.Vector3(x1, y1, z1);
                    const end = new THREE.Vector3(x2, y2, z2);

                    const direction = new THREE.Vector3()
                        .subVectors(end, start);

                    const geometry = new THREE.CylinderGeometry(
                        radius,
                        radius,
                        direction.length(),
                        24
                    );

                    const mesh = new THREE.Mesh(
                        geometry,
                        material
                    );

                    mesh.position.copy(
                        start.clone().add(end).multiplyScalar(0.5)
                    );

                    mesh.quaternion.setFromUnitVectors(
                        new THREE.Vector3(0, 1, 0),
                        direction.normalize()
                    );

                    body3D.add(mesh);

                    return mesh;

                }


                // ==========================================
                // BODY PROPORTIONS
                // ==========================================

                const isFemale =
                    String(patient.gender).toLowerCase() === "female";

                const weightFactor = Math.max(
                    0.88,
                    Math.min(1.18, 0.9 + (patient.weight - 60) / 250)
                );

                const heightFactor = Math.max(
                    0.85,
                    Math.min(1.15, patient.height / 170)
                );


                // Head

                addSphere(
                    0, 2.25, 0,
                    0.39, 0.49, 0.36
                );


                // Neck

                addCylinder(
                    0, 1.72, 0,
                    0, 1.94, 0,
                    0.15,
                    jointMaterial
                );


                // Chest

                const shoulderWidth = isFemale ? 0.65 : 0.76;

                addSphere(
                    0, 1.05, 0,
                    shoulderWidth,
                    0.76,
                    0.39
                );


                // Female-specific external body proportions

                if (isFemale) {

                    addSphere(
                        -0.30, 0.98, 0.28,
                        0.27, 0.25, 0.19
                    );

                    addSphere(
                        0.30, 0.98, 0.28,
                        0.27, 0.25, 0.19
                    );

                }


                // Abdomen

                addSphere(
                    0, 0.05, 0,
                    isFemale ? 0.48 : 0.54,
                    0.66,
                    0.34
                );


                // Pelvis

                addSphere(
                    0, -0.65, 0,
                    isFemale ? 0.61 : 0.55,
                    0.38,
                    0.36
                );


                // Shoulders

                addSphere(
                    -shoulderWidth, 1.43, 0,
                    0.20, 0.23, 0.20,
                    jointMaterial
                );

                addSphere(
                    shoulderWidth, 1.43, 0,
                    0.20, 0.23, 0.20,
                    jointMaterial
                );


                // Upper arms

                addCylinder(
                    -shoulderWidth, 1.42, 0,
                    -1.05, 0.55, 0,
                    0.14
                );

                addCylinder(
                    shoulderWidth, 1.42, 0,
                    1.05, 0.55, 0,
                    0.14
                );


                // Elbows

                addSphere(
                    -1.05, 0.55, 0,
                    0.14, 0.15, 0.14,
                    jointMaterial
                );

                addSphere(
                    1.05, 0.55, 0,
                    0.14, 0.15, 0.14,
                    jointMaterial
                );


                // Lower arms

                addCylinder(
                    -1.05, 0.55, 0,
                    -1.13, -0.25, 0,
                    0.105
                );

                addCylinder(
                    1.05, 0.55, 0,
                    1.13, -0.25, 0,
                    0.105
                );


                // Hands

                addSphere(
                    -1.13, -0.35, 0,
                    0.13, 0.19, 0.12
                );

                addSphere(
                    1.13, -0.35, 0,
                    0.13, 0.19, 0.12
                );


                // Thighs

                addCylinder(
                    -0.29, -0.72, 0,
                    -0.34, -1.75, 0,
                    0.19
                );

                addCylinder(
                    0.29, -0.72, 0,
                    0.34, -1.75, 0,
                    0.19
                );


                // Knees

                addSphere(
                    -0.34, -1.75, 0,
                    0.19, 0.19, 0.19,
                    jointMaterial
                );

                addSphere(
                    0.34, -1.75, 0,
                    0.19, 0.19, 0.19,
                    jointMaterial
                );


                // Lower legs

                addCylinder(
                    -0.34, -1.75, 0,
                    -0.36, -2.60, 0,
                    0.13
                );

                addCylinder(
                    0.34, -1.75, 0,
                    0.36, -2.60, 0,
                    0.13
                );


                // Feet

                addSphere(
                    -0.36, -2.72, 0.12,
                    0.22, 0.12, 0.32
                );

                addSphere(
                    0.36, -2.72, 0.12,
                    0.22, 0.12, 0.32
                );


                // ==========================================
                // INTERNAL VISUAL INDICATORS
                // ==========================================

                const heart = addSphere(
                    0.20, 1.03, 0.43,
                    0.14, 0.16, 0.12,
                    heartMaterial
                );


                // Lungs

                addSphere(
                    -0.25, 1.08, 0.28,
                    0.19, 0.34, 0.10,
                    organMaterial
                );

                addSphere(
                    0.25, 1.08, 0.28,
                    0.19, 0.34, 0.10,
                    organMaterial
                );


                // Spine

                addCylinder(
                    0, 1.55, -0.22,
                    0, -0.45, -0.20,
                    0.035,
                    jointMaterial
                );


                // Medical scanning ring

                const ringGeometry = new THREE.TorusGeometry(
                    1.65,
                    0.012,
                    8,
                    120
                );

                const ringMaterial = new THREE.MeshBasicMaterial({
                    color: 0x21dfff,
                    transparent: true,
                    opacity: 0.65
                });

                const ring = new THREE.Mesh(
                    ringGeometry,
                    ringMaterial
                );

                ring.rotation.x = Math.PI / 2.2;
                body3D.add(ring);


                // Second scanning ring

                const secondRing = new THREE.Mesh(
                    new THREE.TorusGeometry(
                        1.85,
                        0.008,
                        8,
                        120
                    ),
                    new THREE.MeshBasicMaterial({
                        color: 0x287cff,
                        transparent: true,
                        opacity: 0.4
                    })
                );

                secondRing.rotation.x = Math.PI / 2.8;
                secondRing.rotation.y = Math.PI / 3;

                body3D.add(secondRing);


                // Height and weight scaling

                body3D.scale.set(
                    weightFactor * 0.82,
                    heightFactor * 0.82,
                    weightFactor * 0.82
                );


                // Center model

                body3D.position.y = 0;


                // ==========================================
                // HEALTH DATA OVERLAY
                // ==========================================

                if (twinOverlay) {
                    twinOverlay.remove();
                    twinOverlay = null;
                }

                twinOverlay = document.createElement("div");

                twinOverlay.className = "twin-data-overlay";

                twinOverlay.innerHTML = `

                    <div class="twin-overlay-header">
                        <span class="twin-live-dot"></span>
                        DIGITAL TWIN / MANUAL HEALTH DATA
                    </div>

                    <div class="twin-overlay-grid">

                        <div class="twin-data-chip">
                            <span>♥ HEART RATE</span>
                            <strong id="twinHeartValue">-- BPM</strong>
                        </div>

                        <div class="twin-data-chip">
                            <span>◉ BLOOD OXYGEN</span>
                            <strong id="twinOxygenValue">-- %</strong>
                        </div>

                        <div class="twin-data-chip">
                            <span>⌁ TEMPERATURE</span>
                            <strong id="twinTemperatureValue">-- °C</strong>
                        </div>

                        <div class="twin-data-chip">
                            <span>⚖ BMI</span>
                            <strong id="twinBMIValue">--</strong>
                        </div>

                    </div>

                    <div class="twin-overlay-profile">

                        ${escapeHTML(patient.gender)} MODEL
                        &nbsp; · &nbsp;
                        ${patient.age} YEARS
                        &nbsp; · &nbsp;
                        ${patient.height} CM
                        &nbsp; · &nbsp;
                        ${patient.weight} KG

                    </div>

                    <div class="twin-overlay-note">
                        Manually entered readings · Not live sensor data
                    </div>

                `;

                container.appendChild(twinOverlay);

                if (placeholder) {
                    placeholder.style.display = "none";
                }

                showModelStatus(
                    "Digital Patient Twin generated successfully."
                );

                updateTwinReadings();


                // ==========================================
                // HEART PULSE ANIMATION
                // ==========================================

                const clock = new THREE.Clock();

                function animateBody() {

                    if (!body3D || !renderer3D) return;

                    const elapsed = clock.getElapsedTime();

                    const measuredHeartRate =
                        window.mediSenseVitals.heartRate;

                    const pulseSpeed =
                        measuredHeartRate !== null
                            ? Math.max(2, Math.min(8, measuredHeartRate / 12))
                            : 3;

                    const pulse =
                        1 + Math.sin(elapsed * pulseSpeed) * 0.08;

                    heart.scale.set(
                        0.14 * pulse,
                        0.16 * pulse,
                        0.12 * pulse
                    );

                    ring.rotation.z += 0.002;
                    secondRing.rotation.z -= 0.001;

                    heartAnimationFrame =
                        requestAnimationFrame(animateBody);

                }

                animateBody();


                // Save latest profile

                pendingPatient = patient;

            } catch (error) {

                console.error(
                    "Digital Twin generation error:",
                    error
                );

                showModelStatus(
                    "Unable to generate 3D model. Check browser WebGL support."
                );

            }

        };


        // Start Three.js only after renderer assignment

        waitForThreeJS();

    }


    initialize3D();


    // ==========================================
    // 9. MULTI-AGENT AI COUNCIL
    // ==========================================

    const runCouncil = document.getElementById("runCouncil");
    const councilResult = document.getElementById("councilResult");

    if (runCouncil) {

        runCouncil.addEventListener("click", async function () {

            const patient = window.mediSensePatient;

            if (!patient) {

                if (councilResult) {

                    councilResult.innerHTML = `
                        <div class="council-status-card">
                            <span class="council-symbol">⚠</span>
                            <h3>Patient Profile Required</h3>
                            <p>Please update your patient profile before running the AI Council.</p>
                        </div>
                    `;

                }

                return;

            }

            runCouncil.disabled = true;
            runCouncil.textContent = "Analyzing...";

            if (councilResult) {

                councilResult.innerHTML = `
                    <div class="council-loading">
                        <div class="council-loader">✧</div>
                        <h3>AI Council is Working</h3>
                        <p>Five specialized AI agents are organizing your health insights...</p>
                        <div class="council-loading-bar">
                            <span></span>
                        </div>
                    </div>
                `;

            }

            try {

                const response = await fetch(
                    "/api/workspace/council",
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({

                            patient: patient,

                            vitals: window.mediSenseVitals

                        })
                    }
                );

                let data;

                try {

                    data = await response.json();

                } catch (parseError) {

                    throw new Error(
                        "Invalid response received from the server."
                    );

                }

                if (!response.ok) {

                    throw new Error(
                        data.error || "AI Council request failed."
                    );

                }

                if (data.success === false) {

                    throw new Error(
                        data.error || "AI Council analysis failed."
                    );

                }

                if (councilResult) {

                    const report = String(
                        data.result || "No summary received."
                    );

                    const formattedReport = report
                        .replace(/\\n/g, "\n")
                        .replace(/\\\*/g, "*")
                        .replace(/\\#/g, "#")
                        .replace(/\\-/g, "-");

                    const reportHTML = formattedReport
                        .split(/\n/)
                        .map(function (line) {

                            const cleanLine = line.trim();

                            if (!cleanLine || cleanLine === "---") {
                                return "";
                            }

                            if (cleanLine.startsWith("###")) {

                                return `
                                    <h3 class="council-report-heading">
                                        ${escapeHTML(cleanLine.replace(/^#+\s*/, ""))}
                                    </h3>
                                `;

                            }

                            if (
                                cleanLine.startsWith("* ") ||
                                cleanLine.startsWith("- ")
                            ) {

                                return `
                                    <div class="council-report-bullet">
                                        <span>✦</span>
                                        <p>${escapeHTML(cleanLine.substring(2))}</p>
                                    </div>
                                `;

                            }

                            return `
                                <p class="council-report-text">
                                    ${escapeHTML(cleanLine)}
                                </p>
                            `;

                        })
                        .join("");


                    const agents = [

                        {
                            title: "DATA AGENT",
                            icon: "◈",
                            subtitle: "PATIENT DATA INTELLIGENCE"
                        },

                        {
                            title: "RESEARCH AGENT",
                            icon: "⌕",
                            subtitle: "MEDICAL KNOWLEDGE SUPPORT"
                        },

                        {
                            title: "RISK AWARENESS AGENT",
                            icon: "⚠",
                            subtitle: "HEALTH INDICATOR AWARENESS"
                        },

                        {
                            title: "LIFESTYLE AGENT",
                            icon: "✧",
                            subtitle: "WELLNESS INTELLIGENCE"
                        },

                        {
                            title: "CLINICAL SUMMARY",
                            icon: "▤",
                            subtitle: "INTEGRATED HEALTH INSIGHTS"
                        }

                    ];


                    const agentCards = agents.map(function (agent, index) {

                        return `
                            <div class="council-agent-card">

                                <div class="council-agent-icon">
                                    ${agent.icon}
                                </div>

                                <div>
                                    <span class="council-agent-number">
                                        AGENT 0${index + 1}
                                    </span>

                                    <h4>${agent.title}</h4>
                                    <p>${agent.subtitle}</p>
                                </div>

                                <span class="council-agent-check">✓</span>

                            </div>
                        `;

                    }).join("");


                    councilResult.innerHTML = `

                        <div class="council-premium-report">

                            <div class="council-report-header">

                                <div>
                                    <span class="council-report-eyebrow">
                                        ✧ MEDISENSE AI / INTELLIGENCE REPORT
                                    </span>

                                    <h2>Multi-Agent AI Council</h2>

                                    <p>
                                        Five specialized agents · Unified health insights
                                    </p>
                                </div>

                                <span class="council-report-status">
                                    ● GENERATED
                                </span>

                            </div>

                            <div class="council-agent-grid">
                                ${agentCards}
                            </div>

                            <div class="council-report-body">

                                <div class="council-content-heading">
                                    <span>✧</span>

                                    <div>
                                        <h3>AI Council Analysis</h3>
                                        <p>Integrated educational health report</p>
                                    </div>
                                </div>

                                <div class="council-report-content">
                                    ${reportHTML}
                                </div>

                            </div>

                            <div class="council-report-footer">

                                <span>⚕ MEDICAL INFORMATION DISCLAIMER</span>

                                <p>
                                    This AI-generated report is for educational
                                    purposes only. It does not provide a medical
                                    diagnosis or replace professional medical advice.
                                </p>

                            </div>

                        </div>

                    `;

                }

            } catch (error) {

                console.error("AI Council error:", error);

                if (councilResult) {

                    councilResult.innerHTML = `
                        <div class="council-status-card">
                            <span class="council-symbol">⚠</span>
                            <h3>AI Council Unavailable</h3>
                            <p>${escapeHTML(error.message)}</p>
                            <p>Please check your Flask backend and try again.</p>
                        </div>
                    `;

                }

            } finally {

                runCouncil.disabled = false;
                runCouncil.textContent = "✧ Run AI Analysis";

            }

        });

    }

    // ==========================================
    // 10. WHAT-IF HEALTH SIMULATOR
    // DYNAMIC HELPFUL & HARMFUL EFFECT ANALYSIS
    // ==========================================

    const sleepSlider = document.getElementById("sleepSlider");
    const exerciseSlider = document.getElementById("exerciseSlider");
    const waterSlider = document.getElementById("waterSlider");
    const nutritionSlider = document.getElementById("nutritionSlider");

    const sleepValue = document.getElementById("sleepValue");
    const exerciseValue = document.getElementById("exerciseValue");
    const waterValue = document.getElementById("waterValue");
    const nutritionValue = document.getElementById("nutritionValue");

    const runSimulation = document.getElementById("runSimulation");
    const simulationResult = document.getElementById("simulationResult");


    // ==========================================
    // UPDATE SLIDER LABELS
    // ==========================================

    function updateSliderLabels() {

        if (sleepSlider && sleepValue) {
            sleepValue.textContent = sleepSlider.value + " hours";
        }

        if (exerciseSlider && exerciseValue) {
            exerciseValue.textContent = exerciseSlider.value + " days";
        }

        if (waterSlider && waterValue) {
            waterValue.textContent = waterSlider.value + " L";
        }

        if (nutritionSlider && nutritionValue) {
            nutritionValue.textContent = nutritionSlider.value + " / 10";
        }

    }


    [
        sleepSlider,
        exerciseSlider,
        waterSlider,
        nutritionSlider
    ].forEach(function (slider) {

        if (slider) {
            slider.addEventListener("input", updateSliderLabels);
        }

    });

    updateSliderLabels();


    // ==========================================
    // HELPER: CREATE ANALYSIS ITEM
    // ==========================================

    function createSimulationItem(title, description) {

        return `
            <li>
                <strong>${escapeHTML(title)}</strong>
                <p>${escapeHTML(description)}</p>
            </li>
        `;

    }


    // ==========================================
    // SLEEP ANALYSIS
    // ==========================================

    function analyzeSleep(sleep) {

        const helpful = [];
        const harmful = [];

        if (sleep < 5) {

            helpful.push(
                "Maintaining a consistent sleep schedule may help establish a more regular sleep routine."
            );

            harmful.push(
                "Sleeping for this duration is substantially below the commonly recommended adult sleep range and may affect concentration, memory, mood and daytime alertness."
            );

            harmful.push(
                "Repeatedly getting very little sleep may interfere with normal physical recovery and general wellbeing."
            );

            harmful.push(
                "Daytime tiredness and reduced attention may make everyday activities more difficult."
            );

        } else if (sleep < 7) {

            helpful.push(
                "A consistent bedtime and wake-up schedule may support better sleep habits."
            );

            helpful.push(
                "Increasing sleep duration gradually may provide additional recovery time."
            );

            harmful.push(
                "This duration is below the commonly recommended 7–9 hours for most adults."
            );

            harmful.push(
                "Some adults may experience reduced concentration, tiredness or difficulty maintaining energy during the day."
            );

        } else if (sleep <= 9) {

            helpful.push(
                "This duration falls within the commonly recommended 7–9 hours of sleep for most adults."
            );

            helpful.push(
                "Adequate sleep can support memory, concentration, mood and normal body recovery."
            );

            helpful.push(
                "Consistent sleep may help maintain daytime energy and regular daily functioning."
            );

        } else if (sleep <= 10) {

            helpful.push(
                "A longer sleep opportunity may be useful during periods of increased physical activity or recovery."
            );

            harmful.push(
                "This duration is above the usual 7–9 hour adult recommendation. Longer sleep is not automatically harmful, but persistent changes in sleep needs may deserve attention."
            );

        } else {

            helpful.push(
                "Allowing enough time for rest can be important when recovering from unusual physical demands or temporary sleep loss."
            );

            harmful.push(
                "Regularly sleeping for this long is above the usual adult recommendation and may be associated with an irregular sleep schedule or underlying health or sleep-related issues."
            );

            harmful.push(
                "If unusually long sleep continues alongside fatigue or other symptoms, consider discussing it with a healthcare professional."
            );

        }

        return {
            helpful: helpful,
            harmful: harmful
        };

    }


    // ==========================================
    // EXERCISE ANALYSIS
    // ==========================================

    function analyzeExercise(exercise) {

        const helpful = [];
        const harmful = [];

        if (exercise === 0) {

            helpful.push(
                "Starting with short, comfortable walks or light movement may help build a regular activity habit."
            );

            harmful.push(
                "No planned exercise days may mean fewer opportunities to build cardiovascular endurance, muscle strength and physical stamina."
            );

            harmful.push(
                "Long periods of inactivity may contribute to reduced fitness over time."
            );

        } else if (exercise <= 2) {

            helpful.push(
                "Some weekly physical activity can support movement habits, mobility and general fitness."
            );

            helpful.push(
                "Regular activity may help improve stamina when increased gradually and performed safely."
            );

            harmful.push(
                "Only 1–2 exercise days may provide fewer opportunities for regular activity throughout the week."
            );

            harmful.push(
                "Whether this is enough activity depends on session duration, intensity and the type of exercise."
            );

        } else if (exercise <= 4) {

            helpful.push(
                "Exercise spread across 3–4 days can help establish a consistent weekly activity routine."
            );

            helpful.push(
                "Appropriate aerobic activity may support cardiovascular fitness and endurance."
            );

            helpful.push(
                "Including suitable strength exercises may help maintain muscle strength."
            );

            harmful.push(
                "Exercise frequency alone does not establish whether weekly activity meets recommended levels. Session duration and intensity also matter."
            );

            harmful.push(
                "If all activity is concentrated into a few demanding sessions, insufficient recovery may contribute to soreness or fatigue."
            );

        } else if (exercise <= 6) {

            helpful.push(
                "Activity across several days may support cardiovascular fitness, endurance and regular movement habits."
            );

            helpful.push(
                "A combination of aerobic and strength activities may support different aspects of physical fitness."
            );

            harmful.push(
                "Frequent exercise without adequate recovery may contribute to persistent soreness, fatigue or overuse injuries."
            );

            harmful.push(
                "The overall benefit depends on exercise intensity, duration, recovery and individual fitness."
            );

        } else {

            helpful.push(
                "Daily movement can support the development of a consistent physical activity routine."
            );

            helpful.push(
                "A balanced combination of suitable aerobic activity, strength work and mobility may support overall fitness."
            );

            harmful.push(
                "Daily exercise without adequate recovery can increase the possibility of overuse injuries and excessive fatigue."
            );

            harmful.push(
                "Exercise intensity should be adjusted to fitness level, recovery and individual circumstances."
            );

        }

        return {
            helpful: helpful,
            harmful: harmful
        };

    }


    // ==========================================
    // HYDRATION ANALYSIS
    // ==========================================

    function analyzeWater(water) {

        const helpful = [];
        const harmful = [];

        if (water < 1) {

            helpful.push(
                "Tracking daily fluid intake can help build awareness of hydration habits."
            );

            harmful.push(
                "This selected amount may be insufficient for many adults, particularly in warm climates or during physical activity."
            );

            harmful.push(
                "Insufficient fluid intake may contribute to thirst, headache, reduced urine output and dehydration."
            );

        } else if (water < 2) {

            helpful.push(
                "Regular fluid intake throughout the day can support normal hydration."
            );

            helpful.push(
                "Drinking water with meals and during daily activities may help maintain a consistent hydration routine."
            );

            harmful.push(
                "This amount may not meet the needs of every adult. Requirements can increase with heat, sweating, exercise and individual circumstances."
            );

        } else if (water <= 3) {

            helpful.push(
                "This selected intake may provide a useful hydration routine for some adults."
            );

            helpful.push(
                "Adequate hydration supports normal body functions, including temperature regulation and circulation."
            );

            harmful.push(
                "The amount required varies with climate, activity, diet, body size and individual health conditions."
            );

        } else if (water <= 4) {

            helpful.push(
                "Maintaining regular fluid intake may support hydration during active days or warmer conditions."
            );

            harmful.push(
                "More water is not automatically better. Drinking beyond individual needs may be unnecessary."
            );

            harmful.push(
                "Consuming excessive amounts of water, particularly in a short period, can disturb the body's sodium balance."
            );

        } else {

            helpful.push(
                "Maintaining hydration awareness can be useful during physically demanding activities."
            );

            harmful.push(
                "This is a relatively high selected water intake and may exceed the needs of many adults."
            );

            harmful.push(
                "Excessive water consumption, especially when consumed rapidly, can cause dangerously low blood sodium levels."
            );

            harmful.push(
                "Fluid requirements should be individualized, particularly for people with kidney, heart or other conditions affecting fluid balance."
            );

        }

        return {
            helpful: helpful,
            harmful: harmful
        };

    }


    // ==========================================
    // NUTRITION ANALYSIS
    // ==========================================

    function analyzeNutrition(nutrition) {

        const helpful = [];
        const harmful = [];

        if (nutrition <= 2) {

            helpful.push(
                "Improving meal variety gradually may help establish healthier eating habits."
            );

            helpful.push(
                "Adding vegetables, fruits, protein sources and whole grains can improve dietary variety."
            );

            harmful.push(
                "A very low self-rated nutrition score may indicate that dietary variety or balance needs attention."
            );

            harmful.push(
                "A diet lacking variety may make it harder to obtain adequate fibre, vitamins, minerals and protein."
            );

        } else if (nutrition <= 4) {

            helpful.push(
                "There is an opportunity to improve meal quality by including a wider variety of nutrient-rich foods."
            );

            helpful.push(
                "Planning regular meals with vegetables, fruits, protein and whole grains may support better dietary balance."
            );

            harmful.push(
                "A lower nutrition rating may indicate inconsistent meal quality or limited food variety."
            );

            harmful.push(
                "Depending on actual food choices, some important nutrients or fibre may be underrepresented."
            );

        } else if (nutrition <= 6) {

            helpful.push(
                "A moderate nutrition rating provides a starting point for improving food variety and meal balance."
            );

            helpful.push(
                "Including different vegetables, fruits, protein sources and whole grains may support general health."
            );

            harmful.push(
                "A middle-range rating suggests there may still be opportunities to improve dietary consistency and nutrient variety."
            );

            harmful.push(
                "A numerical score alone cannot identify specific nutrient deficiencies or the actual quality of a diet."
            );

        } else if (nutrition <= 8) {

            helpful.push(
                "A relatively strong self-rating may reflect positive eating habits and attention to food quality."
            );

            helpful.push(
                "Maintaining variety across vegetables, fruits, protein sources and whole grains can support balanced nutrition."
            );

            harmful.push(
                "Even a high self-rating cannot guarantee that all nutritional requirements are being met."
            );

            harmful.push(
                "Portion sizes, dietary variety and individual nutritional needs still matter."
            );

        } else {

            helpful.push(
                "A high self-rating suggests confidence in your current nutrition habits."
            );

            helpful.push(
                "Maintaining dietary variety and appropriate portions may help support long-term nutritional balance."
            );

            harmful.push(
                "A high self-reported score does not automatically confirm that the diet is nutritionally complete."
            );

            harmful.push(
                "It is still important to consider food variety, nutrient intake and individual dietary requirements."
            );

        }

        return {
            helpful: helpful,
            harmful: harmful
        };

    }


    // ==========================================
    // GENERATE COMPLETE SCENARIO ANALYSIS
    // ==========================================

    function generateScenarioAnalysis(sleep, exercise, water, nutrition) {

        const sleepAnalysis = analyzeSleep(sleep);
        const exerciseAnalysis = analyzeExercise(exercise);
        const waterAnalysis = analyzeWater(water);
        const nutritionAnalysis = analyzeNutrition(nutrition);

        const helpfulEffects = [
            ...sleepAnalysis.helpful,
            ...exerciseAnalysis.helpful,
            ...waterAnalysis.helpful,
            ...nutritionAnalysis.helpful
        ];

        const harmfulEffects = [
            ...sleepAnalysis.harmful,
            ...exerciseAnalysis.harmful,
            ...waterAnalysis.harmful,
            ...nutritionAnalysis.harmful
        ];

        return {
            helpfulEffects: helpfulEffects,
            harmfulEffects: harmfulEffects
        };

    }


    // ==========================================
    // RUN WHAT-IF SIMULATION
    // ==========================================

    if (runSimulation) {

        runSimulation.addEventListener("click", function () {

            if (
                !sleepSlider ||
                !exerciseSlider ||
                !waterSlider ||
                !nutritionSlider ||
                !simulationResult
            ) {
                return;
            }

            const sleep = Number(sleepSlider.value);
            const exercise = Number(exerciseSlider.value);
            const water = Number(waterSlider.value);
            const nutrition = Number(nutritionSlider.value);


            // Validate slider values

            if (
                !Number.isFinite(sleep) ||
                !Number.isFinite(exercise) ||
                !Number.isFinite(water) ||
                !Number.isFinite(nutrition)
            ) {

                simulationResult.textContent =
                    "Unable to run simulation. Please check the selected values.";

                return;

            }


            // Generate dynamic effects

            const analysis = generateScenarioAnalysis(
                sleep,
                exercise,
                water,
                nutrition
            );


            // Helpful effects HTML

            const helpfulHTML = analysis.helpfulEffects.map(
                function (item) {

                    return createSimulationItem(
                        "Potential Benefit",
                        item
                    );

                }
            ).join("");


            // Harmful effects HTML

            const harmfulHTML = analysis.harmfulEffects.map(
                function (item) {

                    return createSimulationItem(
                        "Potential Concern",
                        item
                    );

                }
            ).join("");


            // Final scenario report

            simulationResult.innerHTML = `

                <div class="simulation-report">

                    <div class="simulation-report-header">

                        <span>✧ MEDISENSE AI / WHAT-IF ANALYSIS</span>

                        <h3>Your What-If Scenario</h3>

                        <p>
                            Possible lifestyle effects based on your selected values.
                        </p>

                    </div>


                    <div class="simulation-scenario-grid">

                        <div class="simulation-scenario-item">

                            <span>◷ SLEEP DURATION</span>

                            <strong>
                                ${sleep} hours
                            </strong>

                            <small>Per day</small>

                        </div>


                        <div class="simulation-scenario-item">

                            <span>⌁ EXERCISE</span>

                            <strong>
                                ${exercise} days
                            </strong>

                            <small>Per week</small>

                        </div>


                        <div class="simulation-scenario-item">

                            <span>◉ WATER INTAKE</span>

                            <strong>
                                ${water} L
                            </strong>

                            <small>Per day</small>

                        </div>


                        <div class="simulation-scenario-item">

                            <span>✧ NUTRITION</span>

                            <strong>
                                ${nutrition}/10
                            </strong>

                            <small>Self-selected rating</small>

                        </div>

                    </div>


                    <div class="simulation-effects-section">

                        <div class="simulation-effects-heading helpful-heading">

                            <span class="simulation-effects-icon">↗</span>

                            <div>

                                <h3>Potential Helpful Effects</h3>

                                <p>
                                    Possible positive effects of your selected lifestyle.
                                </p>

                            </div>

                        </div>


                        <ul class="simulation-effects-list helpful-effects">

                            ${helpfulHTML}

                        </ul>

                    </div>


                    <div class="simulation-effects-section">

                        <div class="simulation-effects-heading harmful-heading">

                            <span class="simulation-effects-icon">⚠</span>

                            <div>

                                <h3>Potential Harmful Effects / Limitations</h3>

                                <p>
                                    Possible concerns and areas that may need attention.
                                </p>

                            </div>

                        </div>


                        <ul class="simulation-effects-list harmful-effects">

                            ${harmfulHTML}

                        </ul>

                    </div>


                    <div class="simulation-interpretation">

                        <span>✧ SCENARIO INTERPRETATION</span>

                        <p>
                            These insights are based on general adult wellness
                            information and the values you selected. They describe
                            possible effects, not guaranteed outcomes.
                        </p>

                        <p>
                            Actual effects depend on your age, health, activity
                            intensity, sleep quality, diet, environment and
                            individual requirements.
                        </p>

                    </div>


                    <div class="simulation-disclaimer">

                        <strong>⚕ MEDICAL INFORMATION DISCLAIMER</strong>

                        <p>
                            This educational simulation does not predict individual
                            health outcomes, diagnose medical conditions or replace
                            professional medical advice. Hydration and nutrition
                            requirements vary between individuals.
                        </p>

                    </div>

                </div>

            `;


            // Scroll to generated report

            simulationResult.scrollIntoView({

                behavior: "smooth",
                block: "start"

            });

        });

    }
    // ==========================================
    // 11. PATIENT JOURNEY - SESSION TRACKER
    // ==========================================

    // Temporary history: automatically resets on page refresh.

    let journeyHistory = [];


    // ==========================================
    // JOURNEY SECTION INFORMATION
    // ==========================================

    const journeyNames = {

        "patient-twin": {
            title: "Digital Patient Twin",
            description: "You visited the Digital Patient Twin section.",
            stage: "PATIENT PROFILE",
            icon: "♧"
        },

        "ai-council": {
            title: "AI Council",
            description: "You explored the Multi-Agent AI Council.",
            stage: "AI INTELLIGENCE",
            icon: "✧"
        },

        "simulator": {
            title: "Health Simulator",
            description: "You explored the What-If Health Simulator.",
            stage: "HEALTH SIMULATION",
            icon: "⌁"
        },

        "case-simulator": {
            title: "Clinical Cases",
            description: "You explored the AI Clinical Case Simulator.",
            stage: "CLINICAL LEARNING",
            icon: "▣"
        }

    };


    // ==========================================
    // RECORD USER SECTION SELECTION
    // ==========================================

    function recordJourneyActivity(sectionId) {

        const info = journeyNames[sectionId];

        // Only the four selected workspace sections are recorded.
        if (!info) return;

        // Prevent duplicate entries when revisiting a section.
        const alreadyExists = journeyHistory.some(function (item) {
            return item.sectionId === sectionId;
        });

        if (alreadyExists) return;

        journeyHistory.push({

            sectionId: sectionId,
            title: info.title,
            description: info.description,
            stage: info.stage,
            icon: info.icon,
            visitedAt: new Date().toISOString()

        });

        renderJourneyTimeline();

    }


    // ==========================================
    // RENDER PATIENT JOURNEY TIMELINE
    // ==========================================

    function renderJourneyTimeline() {

        const timeline = document.getElementById("journeyTimeline");

        if (!timeline) return;


        // Empty state

        if (journeyHistory.length === 0) {

            timeline.innerHTML = `

                <div class="journey-empty">

                    <div class="journey-empty-icon">◷</div>

                    <h3>Your journey starts here</h3>

                    <p>
                        Explore Digital Patient Twin, AI Council,
                        Health Simulator or Clinical Cases.
                        Your selected sections will appear here in order.
                    </p>

                </div>

            `;

            return;

        }


        // User selection order is preserved.

        timeline.innerHTML = journeyHistory.map(function (item, index) {

            const date = new Date(item.visitedAt);

            const dateText = isNaN(date.getTime())
                ? "Visit recorded"
                : date.toLocaleString();

            return `

                <div class="timeline-item journey-activity">

                    <div class="timeline-icon">
                        ${String(index + 1).padStart(2, "0")}
                    </div>

                    <div class="journey-activity-content">

                        <div class="journey-activity-icon">
                            ${escapeHTML(item.icon)}
                        </div>

                        <h3>
                            ${escapeHTML(item.title)}
                        </h3>

                        <p>
                            ${escapeHTML(item.description)}
                        </p>

                        <small>
                            ${escapeHTML(item.stage)}
                        </small>

                        <div class="journey-visit-date">
                            ${escapeHTML(dateText)}
                        </div>

                    </div>

                </div>

            `;

        }).join("");

    }


    // ==========================================
    // INITIALIZE EMPTY JOURNEY
    // ==========================================

    renderJourneyTimeline();

    // ==========================================
    // 12. AI CLINICAL CASE SIMULATOR
    // ==========================================

    const caseData = {

        diabetes: {

            title: "Diabetes Management",

            description:
                "Educational case: A sample adult is learning about blood glucose monitoring, balanced meals and regular physical activity.",

            question:
                "Which of these is commonly used to monitor blood glucose?",

            options: [
                "Blood glucose meter",
                "Thermometer",
                "Blood pressure cuff"
            ],

            answer: 0,

            explanation:
                "A blood glucose meter measures blood glucose. Actual monitoring plans should be discussed with a healthcare professional."

        },


        heart: {

            title: "Heart Health",

            description:
                "Educational case: A sample person wants to understand general cardiovascular wellness.",

            question:
                "Which habit generally supports cardiovascular health?",

            options: [
                "Regular physical activity",
                "Avoiding all movement",
                "Consistently skipping sleep"
            ],

            answer: 0,

            explanation:
                "Regular physical activity can support cardiovascular health. Suitable activity depends on individual circumstances."

        },


        weight: {

            title: "Weight Management",

            description:
                "Educational case: A sample person is exploring balanced nutrition and sustainable activity habits.",

            question:
                "Which approach is generally more sustainable?",

            options: [
                "Balanced meals and regular activity",
                "Extreme crash dieting",
                "Skipping every meal"
            ],

            answer: 0,

            explanation:
                "Balanced nutrition and sustainable activity habits are generally preferable to extreme dieting."

        },


        sleep: {

            title: "Sleep & Stress",

            description:
                "Educational case: A sample person is exploring healthy sleep routines and stress management.",

            question:
                "Which habit can support a consistent sleep routine?",

            options: [
                "Keeping a regular sleep schedule",
                "Changing bedtime every night",
                "Using bright screens all night"
            ],

            answer: 0,

            explanation:
                "A consistent sleep and wake schedule can support healthy sleep habits."

        }

    };


    const caseResult = document.getElementById("caseResult");

    document.querySelectorAll(".case-card").forEach(function (button) {

        button.addEventListener("click", function () {

            if (!caseResult) return;

            const selectedCase = caseData[button.dataset.case];

            if (!selectedCase) return;

            caseResult.innerHTML = `

                <h3>${escapeHTML(selectedCase.title)}</h3>

                <p>${escapeHTML(selectedCase.description)}</p>

                <div class="case-question">

                    <h3>${escapeHTML(selectedCase.question)}</h3>

                    ${selectedCase.options.map(function (option, index) {

                        return `

                            <button
                                class="case-option"
                                data-answer="${index}"
                                type="button">

                                ${escapeHTML(option)}

                            </button>

                        `;

                    }).join("")}

                </div>

                <div id="caseFeedback"></div>

            `;


            caseResult.querySelectorAll(".case-option").forEach(
                function (optionButton) {

                    optionButton.addEventListener("click", function () {

                        const chosen = Number(optionButton.dataset.answer);

                        const feedback =
                            caseResult.querySelector("#caseFeedback");

                        if (!feedback) return;

                        if (chosen === selectedCase.answer) {

                            feedback.innerHTML = `

                                <p class="case-correct">
                                    ✓ Correct answer!
                                </p>

                                <p>
                                    ${escapeHTML(selectedCase.explanation)}
                                </p>

                            `;

                        } else {

                            feedback.innerHTML = `

                                <p class="case-incorrect">
                                    Not quite. Try again.
                                </p>

                            `;

                        }

                    });

                }
            );


            caseResult.scrollIntoView({
                behavior: "smooth",
                block: "center"
            });

        });

    });


    // ==========================================
    // 13. SMART WORKSPACE NAVIGATION
    // ==========================================

    const navigationLinks = document.querySelectorAll(".side-nav a");

    const overviewSection = document.getElementById("overview");

    const sectionIds = [

        "patient-twin",
        "ai-council",
        "simulator",
        "journey",
        "case-simulator",
        "health-readings"

    ];


    const workspaceSections = sectionIds
        .map(id => document.getElementById(id))
        .filter(Boolean);


    function showWorkspaceSection(sectionId) {

        const isOverview = sectionId === "overview";

        recordJourneyActivity(sectionId);

        if (isOverview) {

            if (overviewSection) {
                overviewSection.style.display = "";
            }

            workspaceSections.forEach(function (section) {

                section.style.display = "";
                section.classList.remove("workspace-selected");

            });

        } else {

            if (overviewSection) {
                overviewSection.style.display = "none";
            }

            workspaceSections.forEach(function (section) {

                const shouldShow =
                    section.id === sectionId ||
                    (
                        sectionId === "patient-twin" &&
                        section.id === "health-readings"
                    );

                section.style.display = shouldShow ? "" : "none";

                section.classList.toggle(
                    "workspace-selected",
                    shouldShow
                );

            });

        }


        navigationLinks.forEach(function (link) {

            link.classList.toggle(
                "active",
                link.getAttribute("href") === "#" + sectionId
            );

        });


        window.scrollTo({
            top: 0,
            behavior: "smooth"
        });

    }


    navigationLinks.forEach(function (link) {

        link.addEventListener("click", function (event) {

            const href = link.getAttribute("href");

            if (!href || !href.startsWith("#")) return;

            const sectionId = href.substring(1);

            if (
                sectionId === "overview" ||
                sectionIds.includes(sectionId)
            ) {

                event.preventDefault();

                showWorkspaceSection(sectionId);

                history.replaceState(
                    null,
                    "",
                    "#" + sectionId
                );

            }

        });

    });


    // Initial page section

    const initialSection = window.location.hash.substring(1);

    if (
        initialSection === "overview" ||
        sectionIds.includes(initialSection)
    ) {

        showWorkspaceSection(initialSection);

    } else {

        showWorkspaceSection("overview");

    }


    // ==========================================
    // 14. CLEANUP
    // ==========================================

    window.addEventListener("beforeunload", function () {

        if (animationFrame3D) {
            cancelAnimationFrame(animationFrame3D);
        }

        if (heartAnimationFrame) {
            cancelAnimationFrame(heartAnimationFrame);
        }

        if (resizeObserver3D) {
            resizeObserver3D.disconnect();
        }

        if (resizeHandler3D) {
            window.removeEventListener("resize", resizeHandler3D);
        }

        if (renderer3D) {

            renderer3D.dispose();

            if (renderer3D.domElement.parentNode) {
                renderer3D.domElement.parentNode.removeChild(
                    renderer3D.domElement
                );
            }

        }

    });

});
