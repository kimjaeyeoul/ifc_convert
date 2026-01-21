// IFC-UP 메인 JavaScript

$(document).ready(function () {
    // 파일 업로드 드래그 앤 드롭
    setupFileUpload();

    // alert 자동 닫기
    setTimeout(function () {
        $(".alert").fadeOut('slow');
    }, 5000);
});

function setupFileUpload() {
    const fileInputs = $('input[type="file"]');

    fileInputs.each(function () {
        const input = $(this);
        const wrapper = input.closest('.mb-3');

        // 드래그 앤 드롭 이벤트
        wrapper.on('dragover', function (e) {
            e.preventDefault();
            e.stopPropagation();
            $(this).addClass('dragover');
        });

        wrapper.on('dragleave', function (e) {
            e.preventDefault();
            e.stopPropagation();
            $(this).removeClass('dragover');
        });

        wrapper.on('drop', function (e) {
            e.preventDefault();
            e.stopPropagation();
            $(this).removeClass('dragover');

            const files = e.originalEvent.dataTransfer.files;
            if (files.length > 0) {
                input[0].files = files;
                updateFileLabel(input, files[0].name);
            }
        });

        // 파일 선택 시 라벨 업데이트
        input.on('change', function () {
            const file = this.files[0];
            if (file) {
                updateFileLabel(input, file.name);
            }
        });
    });
}

function updateFileLabel(input, fileName) {
    const label = input.next('label');
    if (label.length) {
        label.text(fileName);
    }
}

// 파일 크기 포맷팅
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

// 확인 다이얼로그
function confirmAction(message) {
    return confirm(message);
}
