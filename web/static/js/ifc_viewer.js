/**
 * IFC 뷰어 - 모든 문제 해결 완료 버전
 * - SimpleRenderer 사용 (PostproductionRenderer 의존성 제거)
 * - 자동 스케일 조정 (작은 모델 자동 확대)
 * - 안전한 material 하이라이트 (clone 오류 해결)
 * - 직접 Raycaster 기반 선택 (FragmentHighlighter 제거)
 */

import * as THREE from 'three';
import * as OBC from 'openbim-components';

class IFCViewer {
    constructor(options = {}) {
        this.container = document.getElementById('viewer-container');
        this.jobId = options.jobId;
        this.ifcUrl = options.ifcUrl;

        this.components = null;
        this.fragments = null;
        this.ifcLoader = null;
        this.model = null;

        // 직접 선택 관리
        this.raycaster = new THREE.Raycaster();
        this.mouse = new THREE.Vector2();

        // 다중 선택 지원
        this.selectedItems = []; // Array of { mesh, instanceId }
        this.restoreData = new Map(); // Map<uuid, { instanceColors: Map<id, color>, originalColor: hex }>
        this.guidCache = new Map(); // GlobalId -> ExpressID

    }

    async init() {
        console.log('✅ IFC Viewer 초기화...');

        try {
            this.components = new OBC.Components();
            this.components.scene = new OBC.SimpleScene(this.components);

            // PostproductionRenderer로 교체 (고품질 렌더링)
            this.components.renderer = new OBC.PostproductionRenderer(this.components, this.container);
            this.components.camera = new OBC.SimpleCamera(this.components);
            this.components.camera.controls.setLookAt(10, 10, 10, 0, 0, 0);
            this.components.raycaster = new OBC.SimpleRaycaster(this.components);

            this.components.init();

            // Post-production 설정 (init 이후에 실행)
            this.components.scene.setup(); // Lights setup

            // ✨ 그래픽 퀄리티 향상 설정
            const renderer = this.components.renderer;
            if (renderer.postproduction) {
                renderer.postproduction.enabled = true;

                // 1. 아웃라인 활성화
                renderer.postproduction.customEffects.outlineEnabled = true;

                // 2. 앰비언트 오클루전 (AO) 품질 대폭 상향
                const sao = renderer.postproduction.customEffects.saoEffect;
                if (sao) {
                    sao.scale = 1.0;       // 해상도 스케일 (0.5 -> 1.0)
                    sao.intensity = 5.0;   // AO 강도 (2.0 -> 5.0)
                    sao.kernelRadius = 30; // AO 반경 (20 -> 30)
                    sao.bias = 0.01;       // 노이즈 감소
                }

                // 3. 톤 매핑 및 감마 (Three.js WebGLRenderer 접근)
                const webglRenderer = renderer.get();
                webglRenderer.toneMapping = THREE.ACESFilmicToneMapping;
                webglRenderer.toneMappingExposure = 1.2;
                webglRenderer.useLegacyLights = false;

                // 4. 고해상도 지원 (디바이스 픽셀 비율 적용)
                const pixelRatio = Math.min(window.devicePixelRatio, 2.0); // 최대 2배까지만 (성능 고려)
                webglRenderer.setPixelRatio(pixelRatio);

                console.log(`✨ Post-production 고품질 설정 완료 (Ratio: ${pixelRatio})`);
            }

            this.fragments = new OBC.FragmentManager(this.components);

            this.ifcLoader = new OBC.FragmentIfcLoader(this.components);
            this.ifcLoader.settings.wasm = {
                path: window.STATIC_URL + "libs/ThatOpen/",
                absolute: false
            };
            this.ifcLoader.settings.webIfc.COORDINATE_TO_ORIGIN = true;
            this.ifcLoader.settings.webIfc.OPTIMIZE_PROFILES = true;

            new OBC.SimpleGrid(this.components);
            this.setupMouseEvents();
            this.setupTreeUI();

            console.log('✅ 초기화 완료');

            if (this.ifcUrl) await this.loadIFC(this.ifcUrl);
            this.loadSummary();

        } catch (error) {
            console.error('❌ 초기화 실패:', error);
            this.showLoading(false);
            alert('뷰어 초기화 실패: ' + error.message);
        }
    }

    setupMouseEvents() {
        const canvas = this.container.querySelector('canvas');
        if (!canvas) return;

        canvas.addEventListener('click', (event) => {
            const rect = canvas.getBoundingClientRect();
            this.mouse.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
            this.mouse.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;

            this.raycaster.setFromCamera(this.mouse, this.components.camera.get());

            if (this.model) {
                const intersects = this.raycaster.intersectObjects(this.model.children, true);

                if (intersects.length > 0) {
                    // InstancedMesh의 경우 instanceId 전달
                    this.selectElement(intersects[0].object, intersects[0].instanceId);
                } else {
                    this.clearSelection();
                }
            }
        });
    }

    selectElement(mesh, instanceId = null) {
        // 호환성 유지용 메서드
        const targets = [{ mesh, instanceId }];
        this.highlightElements(targets);

        // 속성 로딩 및 UI 업데이트 (단일 클릭 시)
        let expressID = null;
        if (mesh.fragment && mesh.fragment.ids && mesh.fragment.ids.size > 0 && instanceId !== null) {
            const idStr = mesh.fragment.getItemID(instanceId);
            if (idStr) expressID = Number(idStr);
        }
        if (!expressID) expressID = this.getExpressIdFromMesh(mesh);

        if (expressID) {
            if (this.propertiesCache && this.propertiesCache.has(expressID)) {
                this.updateUI(this.propertiesCache.get(expressID));
            } else {
                this.loadProperties(expressID);
            }
            // Highlight Summary (Type based)
            this.highlightSummaryType(mesh);
        }
    }



    highlightSummaryType(mesh) {
        // 기존 하이라이트 제거
        const highlights = document.querySelectorAll('.summary-highlight');
        highlights.forEach(el => el.classList.remove('summary-highlight', 'table-warning'));

        let type = null;

        // 1. Mesh 이름이나 타입 속성 확인
        if (mesh.type) type = mesh.type; // Three.js Object type이 아니라 IFC Type

        // 2. propertiesCache 조회 시도
        const expressID = this.getExpressIdFromMesh(mesh);

        if (expressID && this.propertiesCache && this.propertiesCache.has(expressID)) {
            const props = this.propertiesCache.get(expressID);
            if (props.common && props.common.Class) {
                type = props.common.Class.toUpperCase(); // IFCWALL
            }
        }

        if (!type && mesh.name && mesh.name.startsWith('IFC')) {
            type = mesh.name.split('_')[0].toUpperCase();
        }

        if (type) {
            console.log(`💡 합계 탭 하이라이트 시도: ${type}`);
            // type-IFCWALL 같은 ID를 찾음
            const rowId = `type-${type}`;
            const row = document.getElementById(rowId);

            if (row) {
                row.classList.add('table-warning'); // Bootstrap 강조 클래스
                row.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
        }
    }

    getExpressIdFromMesh(mesh) {
        if (mesh.fragment && mesh.fragment.ids && mesh.fragment.ids.size > 0) {
            return Array.from(mesh.fragment.ids)[0];
        } else if (mesh.expressID !== undefined) {
            return mesh.expressID;
        } else if (mesh.geometry?.attributes?.expressID) {
            const ids = mesh.geometry.attributes.expressID.array;
            if (ids && ids.length > 0) return ids[0];
        }
        return null;
    }

    clearSelection() {
        if (this.selectedItems.length === 0) return;

        // Restore Colors
        for (const { mesh, instanceId } of this.selectedItems) {
            const restoreEntry = this.restoreData.get(mesh.uuid);
            if (!restoreEntry) continue;

            // 1. InstancedMesh
            if (mesh.isInstancedMesh && mesh.instanceColor && instanceId !== null) {
                const color = restoreEntry.instanceColors.get(instanceId);
                if (color) {
                    mesh.instanceColor.setXYZ(instanceId, color[0], color[1], color[2]);
                    mesh.instanceColor.needsUpdate = true;
                }
            }
            // 2. 일반 Mesh
            else if (mesh.material && mesh.material.color && restoreEntry.originalColor !== null) {
                mesh.material.color.setHex(restoreEntry.originalColor);
            }
        }

        this.selectedItems = [];
        this.restoreData.clear();
        this.selectedMesh = null; // 호환성
        this.clearTabs();
    }

    // ... (loadIFC omitted) ...

    highlightByExpressId(expressID) {
        // 단일 ID 호환성 유지
        this.highlightMultipleByIds([expressID]);
    }

    highlightMultipleByIds(ids, guids = [], loadProps = true) {
        if (!this.model) return;
        if (!this.meshCache) this.buildMeshCache();

        this.clearSelection();

        const targets = [];
        const uniqueIds = new Set(ids.map(id => Number(id))); // Ensure numbers

        // GUID를 ID로 변환하여 추가
        if (guids && guids.length > 0) {
            guids.forEach(guid => {
                if (this.guidCache.has(guid)) {
                    uniqueIds.add(this.guidCache.get(guid));
                }
            });
        }

        // 캐시에서 메쉬 찾기
        uniqueIds.forEach(id => {
            const mesh = this.meshCache.get(id);
            if (mesh) {
                let instanceId = null;

                // InstancedMesh 처리
                if (mesh.isInstancedMesh && mesh.fragment) {
                    for (let i = 0; i < mesh.count; i++) {
                        const itemId = mesh.fragment.getItemID(i);
                        if (uniqueIds.has(Number(itemId))) {
                            targets.push({ mesh, instanceId: i });
                        }
                    }
                } else {
                    // 일반 메쉬
                    targets.push({ mesh, instanceId: null });
                }
            }
        });

        if (targets.length > 0) {
            console.log(`🎯 트리 선택: ${targets.length}개 요소 하이라이트`);
            this.highlightElements(targets);

            // 속성 로딩 (옵션)
            if (loadProps) {
                // ExpressID 찾기 (FragmentMesh 지원)
                let expressID = null;
                const first = targets[0];
                const mesh = first.mesh;

                // ... (기존 ExpressID 찾기 로직 재사용)
                if (mesh.fragment && mesh.fragment.ids && mesh.fragment.ids.size > 0 && first.instanceId !== null) {
                    const idStr = mesh.fragment.getItemID(first.instanceId);
                    if (idStr) expressID = Number(idStr);
                }
                if (!expressID) expressID = this.getExpressIdFromMesh(mesh);

                if (expressID) {
                    if (this.propertiesCache && this.propertiesCache.has(expressID)) {
                        this.updateUI(this.propertiesCache.get(expressID));
                    } else {
                        this.loadProperties(expressID);
                    }
                    // Highlight Summary (Type based)
                    this.highlightSummaryType(mesh);
                }
            }
        } else {
            console.warn(`⚠️ 선택된 요소가 3D 모델에 없습니다.`);
            // ... (logging omitted)
        }
    }

    highlightElements(targets) {
        this.selectedItems = targets;

        for (const { mesh, instanceId } of targets) {
            // Restore 데이터 초기화 (메쉬별로 한 번만)
            if (!this.restoreData.has(mesh.uuid)) {
                this.restoreData.set(mesh.uuid, {
                    instanceColors: new Map(), // instanceId -> [r,g,b]
                    originalColor: null
                });
            }
            const restoreEntry = this.restoreData.get(mesh.uuid);

            // 1. InstancedMesh
            if (mesh.isInstancedMesh && mesh.instanceColor && instanceId !== null) {
                // 이미 저장된 색상이 없으면 저장
                if (!restoreEntry.instanceColors.has(instanceId)) {
                    restoreEntry.instanceColors.set(instanceId, [
                        mesh.instanceColor.getX(instanceId),
                        mesh.instanceColor.getY(instanceId),
                        mesh.instanceColor.getZ(instanceId)
                    ]);
                }
                // 초록색 적용
                mesh.instanceColor.setXYZ(instanceId, 0, 1, 0);
                mesh.instanceColor.needsUpdate = true;
            }
            // 2. 일반 Mesh
            else if (mesh.material) {
                if (Array.isArray(mesh.material)) {
                    // 복잡해서 패스하거나 첫번째만
                } else if (mesh.material.color) {
                    if (restoreEntry.originalColor === null) {
                        restoreEntry.originalColor = mesh.material.color.getHex();
                    }
                    mesh.material.color.setHex(0x00ff00);
                }
            }
        }
        // highlightElements에서는 더 이상 UI 업데이트 로직을 
        // 자동으로 호출하지 않도록 위로 이동시킴 (highlightMultipleByIds로)
        // 하지만 단일 선택(클도) 호환성을 위해 selectElement -> highlightElements 경로는?
        // selectElement -> highlightElements를 호출하므로, 
        // 여기서 UI 업데이트를 제거하면 클릭 선택 시 UI가 업데이트 안됨.

        // 해결책: highlightElements를 순수 색상 변경용으로 두고,
        // UI 업데이트는 호출자가 담당하도록 리팩토링이 이상적.
        // 여기서는 highlightMultipleByIds 내에서 loadProps 체크하고 있으므로
        // highlightElements 함수 내의 UI 업데이트 부분을 제거하고,
        // selectElement 등 다른 호출자도 수정해야 함.

        // 그러나 안전한 변경을 위해:
        // highlightMultipleByIds가 원래 로직을 덮어쓰고 있는데
        // highlightElements가 호출되면 무조건 UI 업데이트를 하던 기존 로직이 있음.
        // highlightMultipleByIds에서 highlightElements를 호출하면 UI업데이트가 일어남.

        // 따라서 highlightElements 함수 내의 UI 업데이트 블록을 제거해야 함.
        // 그리고 selectElement에서 UI 업데이트를 호출해주어야 함.
    }

    async loadIFC(url) {
        this.showLoading(true);

        try {
            console.log('📥 다운로드 중...');

            const response = await fetch(url);
            if (!response.ok) throw new Error('다운로드 실패');

            const data = await response.arrayBuffer();
            const buffer = new Uint8Array(data);

            console.log('✅ 다운로드 완료:', (buffer.length / 1024 / 1024).toFixed(2), 'MB');
            console.log('🔄 파싱 중...');

            this.model = await this.ifcLoader.load(buffer);

            console.log('✅ 로드 완료. Children:', this.model.children.length);

            this.components.scene.get().add(this.model);

            // 크기 확인 및 스케일 조정
            const bbox = new THREE.Box3().setFromObject(this.model);
            const size = new THREE.Vector3();
            bbox.getSize(size);
            const center = new THREE.Vector3();
            bbox.getCenter(center);

            const maxDim = Math.max(size.x, size.y, size.z);
            console.log('📏 크기:', size, '/ 최대:', maxDim.toFixed(3), 'm');

            // 1m 미만이면 100배 확대
            if (maxDim < 1.0) {
                this.model.scale.set(100, 100, 100);
                console.log(`⚡ ${maxDim.toFixed(3)}m로 너무 작아 100배 확대`);

                bbox.setFromObject(this.model);
                bbox.getSize(size);
                bbox.getCenter(center);
                console.log('📏 확대 후:', size);
            }

            // 카메라 조정
            try {
                const fragmentBbox = new OBC.FragmentBoundingBox(this.components);
                fragmentBbox.add(this.model);
                const fbbox = fragmentBbox.getMesh();
                fragmentBbox.reset();
                this.components.camera.controls.fitToSphere(fbbox, true);
            } catch (e) {
                const distance = Math.max(size.x, size.y, size.z) * 2;
                this.components.camera.controls.setLookAt(
                    center.x + distance, center.y + distance, center.z + distance,
                    center.x, center.y, center.z
                );
            }

            this.showLoading(false);
            console.log('🎉 준비 완료!');

        } catch (error) {
            console.error('❌ 로드 실패:', error);
            this.showLoading(false);
            alert('IFC 로드 실패: ' + error.message);
        }
    }

    async loadProperties(expressID) {
        // 캐시 초기화
        if (!this.propertiesCache) {
            this.propertiesCache = new Map();
        }

        try {
            const response = await fetch(`/api/jobs/${this.jobId}/elements/${expressID}/properties/`);
            if (!response.ok) return;

            const data = await response.json();

            // 캐시 저장
            this.propertiesCache.set(expressID, data);

            console.log('✅ 속성:', data);
            this.updateUI(data);
        } catch (error) {
            console.error('속성 로딩 실패:', error);
        }
    }

    updateUI(data) {
        this.updateTab1(data.common || {});
        this.updateTab2(data.classification);
        this.updateTab3(data.specification || {});
        this.updateTab4(data.information || {});
        this.updateTab5(data.quantities || {});
    }

    updateTab1(data) {
        document.getElementById('tab1').innerHTML = `
            <table class="property-table">
                <tbody>
                    <tr><th>Name</th><td>${this.esc(data.Name || '-')}</td></tr>
                    <tr><th>Tag</th><td><span class="badge bg-primary">${this.esc(data.Tag || '-')}</span></td></tr>
                    <tr><th>Class</th><td>${this.esc(data.Class || '-')}</td></tr>
                    <tr><th>ObjectType</th><td>${this.esc(data.ObjectType || '-')}</td></tr>
                    <tr><th>GlobalId</th><td><code>${this.esc(data.GlobalId || '-')}</code></td></tr>
                    <tr><th>ExpressID</th><td><code>${data.ExpressID || '-'}</code></td></tr>
                </tbody>
            </table>
        `;
    }

    updateTab2(data) {
        if (!data) {
            document.getElementById('tab2').innerHTML = '<div class="empty-state"><p>분류 정보 없음</p></div>';
            return;
        }

        const levels = ['업무분야', '시설분류대', '시설분류중', '시설분류소', '대공종', '중공종', '소공종'];
        let html = '<div class="classification-tree">';

        levels.forEach((key, i) => {
            html += `<div class="classification-level">
                <div class="level-label">Lv${i + 1}: ${key}</div>
                <div class="level-value">${this.esc(data[key] || '-')}</div>
            </div>`;
        });

        if (data._identification) {
            html += `<div class="classification-code"><strong>분류 코드:</strong> <code>${this.esc(data._identification)}</code></div>`;
        }

        html += '</div>';
        document.getElementById('tab2').innerHTML = html;
    }

    updateTab3(data) {
        if (!data || Object.keys(data).length === 0) {
            document.getElementById('tab3').innerHTML = '<div class="empty-state"><p>속성 정보 없음</p></div>';
            return;
        }

        let html = '';
        for (const [psetName, props] of Object.entries(data)) {
            html += `<div class="pset-group"><div class="pset-title">${this.esc(psetName)}</div><table class="property-table"><tbody>`;
            for (const [k, v] of Object.entries(props)) {
                html += `<tr><th>${this.esc(k)}</th><td>${this.esc(String(v))}</td></tr>`;
            }
            html += '</tbody></table></div>';
        }
        document.getElementById('tab3').innerHTML = html;
    }

    updateTab4(data) {
        document.getElementById('tab4').innerHTML = `
            <table class="property-table">
                <tbody>
                    <tr><th>Type</th><td>${this.esc(data.Type || '-')}</td></tr>
                    <tr><th>Has Placement</th><td>${data.HasPlacement ? '✓' : '✗'}</td></tr>
                </tbody>
            </table>
        `;
    }

    updateTab5(data) {
        if (!data || Object.keys(data).length === 0) {
            document.getElementById('tab5').innerHTML = '<div class="empty-state"><p>수량 정보 없음</p></div>';
            return;
        }

        let html = '<table class="property-table"><tbody>';
        for (const [k, v] of Object.entries(data)) {
            html += `<tr><th>${this.esc(k)}</th><td>${v.toFixed(3)}</td></tr>`;
        }
        html += '</tbody></table>';
        document.getElementById('tab5').innerHTML = html;
    }

    updateTab6(data) {
        const hasQuantities = data?.quantities && Object.keys(data.quantities).length > 0;
        const hasBOM = data?.detailed_summary && Object.keys(data.detailed_summary).length > 0;

        if (!hasQuantities && !hasBOM) {
            document.getElementById('tab6').innerHTML = '<div class="empty-state"><p>수량 데이터 없음</p></div>';
            return;
        }

        const unitMap = { Length: 'm', GrossArea: 'm²', NetVolume: 'm³', Weight: 'kg' };
        const nameMap = { Length: '길이', GrossArea: '면적', NetVolume: '부피', Weight: '무게' };

        let html = '<div class="p-3">';

        // 1. 주요 수량 요약 (데이터가 있을 때만)
        // 1. 주요 수량 요약 (데이터가 있을 때만)
        if (hasQuantities) {
            html += '<h6>수량 합계</h6><table class="table table-sm table-bordered"><thead class="table-light"><tr><th>항목</th><th>합계</th><th>단위</th></tr></thead><tbody>';

            for (const [k, v] of Object.entries(data.quantities)) {
                // 전체 합계 행
                html += `<tr class="table-secondary">
                    <td><strong>${nameMap[k] || k} 전체</strong></td>
                    <td class="text-end"><strong>${v.total.toFixed(2)}</strong></td>
                    <td class="text-center">${unitMap[k] || ''}</td>
                </tr>`;

                // 객체별 상세 내역 (by_type)
                if (v.by_type && Object.keys(v.by_type).length > 0) {
                    const sortedTypes = Object.entries(v.by_type).sort((a, b) => b[1] - a[1]);
                    for (const [type, val] of sortedTypes) {
                        // 하이라이트를 위한 ID 부여 (예: type-IFCWALL)
                        const rowId = `type-${type.toUpperCase()}`;
                        html += `<tr id="${rowId}">
                            <td class="ps-4 small text-muted">- ${type}</td>
                            <td class="text-end small">${val.toFixed(2)}</td>
                            <td class="text-center small">${unitMap[k] || ''}</td>
                        </tr>`;
                    }
                }
            }
            html += '</tbody></table>';
        }

        html += '</tbody></table>';

        if (data.type_counts && Object.keys(data.type_counts).length > 0) {
            html += `<h6 class="mt-4">타입별 개수</h6><p class="text-muted small">총 ${data.total_elements}개</p><table class="table table-sm table-bordered"><thead class="table-light"><tr><th>IFC 타입</th><th>개수</th></tr></thead><tbody>`;
            const sorted = Object.entries(data.type_counts).sort((a, b) => b[1] - a[1]).slice(0, 15);
            for (const [t, c] of sorted) {
                html += `<tr><td><code>${this.esc(t)}</code></td><td>${c}</td></tr>`;
            }
            html += '</tbody></table>';
        }

        // 1. 상세 내역 (BOM) 테이블
        if (data.detailed_summary && Object.keys(data.detailed_summary).length > 0) {
            html += '<h6 class="mt-4">상세 내역 (BOM)</h6><table class="table table-sm table-bordered table-striped"><thead class="table-light"><tr><th>품목</th><th>규격</th><th>합계</th><th>단위</th><th>개수</th></tr></thead><tbody>';

            // 이름순 정렬
            const sortedBOM = Object.values(data.detailed_summary).sort((a, b) => a.name.localeCompare(b.name));

            for (const item of sortedBOM) {
                html += `<tr>
                    <td>${this.esc(item.name)}</td>
                    <td>${this.esc(item.spec)}</td>
                    <td class="text-end fw-bold">${item.total.toLocaleString(undefined, { maximumFractionDigits: 2 })}</td>
                    <td class="text-center">${item.unit}</td>
                    <td class="text-center">${item.count}</td>
                </tr>`;
            }
            html += '</tbody></table>';
        }

        html += '</div>';
        document.getElementById('tab6').innerHTML = html;
    }

    async loadSummary() {
        try {
            const response = await fetch(`/api/jobs/${this.jobId}/summary/`);
            if (!response.ok) throw new Error('합계 조회 실패');
            const data = await response.json();
            console.log('✅ 합계:', data);
            this.updateTab6(data);
        } catch (error) {
            console.error('합계 실패:', error);
            document.getElementById('tab6').innerHTML = '<div class="empty-state"><p>합계 로드 실패</p></div>';
        }
    }

    async loadModelTree() {
        try {
            const response = await fetch(`/api/jobs/${this.jobId}/tree/`);
            if (!response.ok) throw new Error('트리 조회 실패');
            const treeData = await response.json();

            $('#jstree-container').jstree({
                'core': {
                    'data': treeData,
                    'themes': {
                        'name': 'default',
                        'responsive': true
                    }
                },
                'types': {
                    'default': { 'icon': 'bi bi-folder' },
                    'element': { 'icon': 'bi bi-box' }
                },
                'plugins': ['types', 'search']
            });

            // 노드 선택 이벤트
            // 노드 선택 이벤트
            $('#jstree-container').on('select_node.jstree', (e, data) => {
                const tree = $('#jstree-container').jstree(true);
                const guids = [];

                // 재귀적으로 모든 하위 노드에서 GlobalId 수집
                const collectGuids = (nodeId) => {
                    const node = tree.get_node(nodeId);
                    if (!node) return;

                    // 모든 GlobalId 수집 (meshCache에 없는 것은 자동으로 무시됨)
                    if (node.data && node.data.globalId) {
                        guids.push(node.data.globalId);
                    }

                    // 자식 노드들도 재귀적으로 처리
                    if (node.children && node.children.length > 0) {
                        node.children.forEach(childId => collectGuids(childId));
                    }
                };

                // 선택된 노드부터 시작하여 모든 GlobalId 수집
                collectGuids(data.node.id);

                // GUID만 사용하여 하이라이트
                if (guids.length > 0) {
                    console.log(`🎯 수집된 GUIDs: ${guids.length}개`);
                    // loadProps = false: 자식 객체들의 속성을 로드하지 않음
                    this.highlightMultipleByIds([], guids, false);

                    // 대신 선택된 WBS 노드(폴더)의 속성을 로드
                    console.log(`📂 WBS 폴더 정보 로드: ${data.node.text} (ID: ${data.node.id})`);
                    this.loadProperties(data.node.id);
                } else {
                    console.warn('⚠️ 선택된 노드와 하위 노드에 GlobalId가 없습니다.');
                }
            });

            console.log('✅ 모델 트리 로드 완료');

        } catch (error) {
            console.error('트리 로드 실패:', error);
            $('#jstree-container').html('<div class="empty-state"><p>트리 로드 실패</p></div>');
        }
    }




    buildMeshCache() {
        console.time('MeshCache');
        this.meshCache = new Map();
        let fragmentCount = 0;
        let geometryIdCount = 0;
        let firstFragmentIds = null;

        this.model.traverse((child) => {
            if (child.isMesh) {
                // 1. FragmentMesh (ids Set을 가진 경우)
                if (child.fragment && child.fragment.ids) {
                    fragmentCount++;
                    if (!firstFragmentIds) firstFragmentIds = Array.from(child.fragment.ids);

                    for (const id of child.fragment.ids) {
                        this.meshCache.set(Number(id), child);
                    }
                }
                // 2. Geometry attribute
                else if (child.geometry?.attributes?.expressID) {
                    geometryIdCount++;
                    const ids = child.geometry.attributes.expressID.array;
                    for (const id of ids) {
                        this.meshCache.set(Number(id), child);
                    }
                }
                // 3. Direct property
                else if (child.expressID !== undefined) {
                    this.meshCache.set(Number(child.expressID), child);
                }
            }
        });
        console.timeEnd('MeshCache');
        console.log(`💾 메쉬 캐시 생성 완료: ${this.meshCache.size}개 요소`);
        console.log(`   - Fragments with IDs: ${fragmentCount}`);
        console.log(`   - Meshes with Geometry IDs: ${geometryIdCount}`);

        // GlobalId 캐시 빌드 (모델 프로퍼티가 있는 경우)
        const properties = this.model.properties || this.model._properties;

        if (properties) {
            // properties가 함수일 수도 있고 객체일 수도 있음
            const propsObj = (typeof properties === 'function') ? properties() : properties;

            console.time('GUIDCache');
            // 1. 모든 속성에서 GUID 매핑 (Base)
            for (const [expressID, props] of Object.entries(propsObj)) {
                if (props.GlobalId) {
                    this.guidCache.set(props.GlobalId.value, Number(expressID));
                }
            }

            // 2. Mesh에 해당하는 ID로 덮어쓰기 (Priority)
            // 메쉬 ID가 실제 3D 뷰어에서 사용되는 ID이므로, GUID 조회 시 이 ID가 반환되도록 강제함
            let overwriteCount = 0;
            for (const [meshId, mesh] of this.meshCache) {
                const props = propsObj[meshId];
                if (props && props.GlobalId) {
                    this.guidCache.set(props.GlobalId.value, meshId);
                    overwriteCount++;
                }
            }
            console.timeEnd('GUIDCache');
            console.log(`   - Pass 2: ${overwriteCount}개 GUID를 Mesh ID로 덮어씀`);
            console.log(`💾 GUID 캐시 생성 완료: ${this.guidCache.size}개 요소`);
        } else {
            console.warn('⚠️ 모델 프로퍼티(_properties)가 없어 GUID 캐시를 생성할 수 없습니다.');
        }
    }


    setupTreeUI() {
        // 트리 토글 버튼
        const treePanel = document.getElementById('model-tree-panel');
        const btnToggle = document.getElementById('btn-toggle-tree');
        const btnClose = document.getElementById('btn-close-tree');

        // 초기 상태: 열림
        // treePanel.classList.remove('hidden');

        btnToggle.addEventListener('click', () => {
            treePanel.classList.toggle('hidden');
            btnToggle.classList.toggle('active');
        });

        btnClose.addEventListener('click', () => {
            treePanel.classList.add('hidden');
            btnToggle.classList.remove('active');
        });

        // 초기 로드
        this.loadModelTree();
    }

    clearTabs() {
        for (let i = 1; i <= 5; i++) {
            document.getElementById(`tab${i}`).innerHTML = '<div class="empty-state"><p>요소를 선택하세요</p></div>';
        }
    }

    fitToView() {
        if (!this.model) return;
        try {
            const fragmentBbox = new OBC.FragmentBoundingBox(this.components);
            fragmentBbox.add(this.model);
            const bbox = fragmentBbox.getMesh();
            fragmentBbox.reset();
            this.components.camera.controls.fitToSphere(bbox, true);
        } catch (e) {
            console.warn('Fit 실패:', e);
            // Fallback
            // Fallback
            this.components.camera.controls.setLookAt(10, 10, 10, 0, 0, 0);
        }
    }

    showLoading(show) {
        const overlay = document.getElementById('loading-overlay');
        if (overlay) overlay.classList.toggle('hidden', !show);
    }

    esc(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// 초기화
let viewer = null;
document.addEventListener('DOMContentLoaded', async () => {
    viewer = new IFCViewer({
        jobId: window.JOB_ID,
        ifcUrl: window.IFC_URL
    });

    await viewer.init();

    document.getElementById('btn-fit-view')?.addEventListener('click', () => viewer.fitToView());
    document.getElementById('btn-reset-view')?.addEventListener('click', () => {
        viewer.components.camera.controls.setLookAt(10, 10, 10, 0, 0, 0);
    });

    window.viewer = viewer;
    console.log('💡 window.viewer 사용 가능');
});
