import re
import unicodedata
from collections.abc import Callable

# Chỉ chuyển từ vựng học tập sang dịch vụ ngoài. Không chép nguyên văn trường tự do
# vì tên, địa chỉ, liên hệ có thể nằm ngay trong yêu cầu, nội dung dạy và bài tập.
_TERMS = frozenset(
    """
giảm tăng tải nhẹ bớt thêm bổ sung bỏ đổi chuyển thay thế giữ nguyên chỉ tuần buổi phần
trước sau đầu giữa cuối học kỳ kì thi kiểm tra ôn tập củng cố luyện đề đánh giá khảo sát
giữa kỳ giảm tốc nghỉ dành thời lượng đổi thứ tự môn kỹ năng rèn giải quyết vấn đề
tập trung chú ý cố gắng chăm chỉ tiếp thu xuất sắc theo kịp vững đầy đủ ghi nhớ phương pháp
điều kiện rút gọn nâng dần khó khăn ví dụ minh họa theo chủ đề yếu nhất bổ trợ tốc độ
phân bổ lại cần muốn giúp yêu cầu ưu tiên chú trọng trung vào kỹ năng mục tiêu đạt điểm
để cho về với theo từng từ đến và hoặc không chưa đã còn được có nhiều ít hơn dần mỗi
chậm nhanh vừa dễ khó cơ bản nâng cao mất gốc lấy nền tảng kiến thức yếu thiếu chắc hiểu
nắm tốt khá cải thiện tiến bộ rõ rệt ổn định tự giác tin chủ động tích cực hoàn thành đầy
đủ đúng hạn trễ sai sót hay nhầm lẫn quên nhớ thuộc chính xác cẩn thận trình bày giải thích
làm bài nhà thực hành áp dụng vận chuẩn bị đọc viết nghe nói phát âm giao tiếp từ vựng
ngữ pháp từ loại cấu trúc câu thì quá khứ hiện tại tương lai đơn hoàn thành đoạn văn nghị
luận phân tích tác phẩm thơ truyện miêu tả chính tả luận điểm dẫn chứng tiếng anh việt
ielts toeic reading writing listening speaking band grammar vocabulary test mock sgk sách
giáo khoa chuyên đề ví dụ trắc nghiệm tự luận mô phỏng thử thpt tốt nghiệp lớp đại số
hình học phẳng không gian toán tính cộng trừ nhân chia bảng cửu chương thập phân phần
trăm tỉ tỷ lệ biểu thức đa thức biến đổi căn bậc hai ba nhất hằng đẳng bất phương trình
hệ hàm đồ thị lượng giác góc sin cos tan logarit mũ giới liên tục đạo hàm tích nguyên
khảo sát đồng nghịch cực trị xác suất thống kê tổ hợp chỉnh hoán vị đếm cấp số dãy quy
tắc vectơ vector tọa độ mặt đường thẳng tròn tiếp tuyến tam giác vuông cân đều song
chứng minh diện thể chu vi cạnh dài rộng cao khối chóp trụ cầu hình chữ nhật định lý
vật lí lực chuyển động điện từ trường sóng dao động quang nhiệt hóa hoá phản ứng chất
axit bazơ hữu vô cơ nguyên tử phân tử mol oxi khử sinh tế bào di truyền gen hệ thái
lịch sử địa lí biểu đồ dữ liệu tin lập trình thuật toán vòng lặp mảng python cặp chuỗi
""".split()
)
_CONTACT = re.compile(
    r"\S*@\S*|(?:https?://|www\.)\S+|(?:\+?\d[\s()./-]*){7,}"
    r"|\b(?:địa chỉ|đường số|phường|quận|liên hệ|điện thoại|sđt|zalo|email|họ tên)\b[^,;\n]*",
    re.IGNORECASE,
)
_TOKEN = re.compile(r"[^\W\d_]+|\d+(?:[.,]\d+)?|[–-]")


def learning_filter(*private_values: str | None) -> Callable[[str | None], str]:
    # Một số tên riêng cũng là từ học tập (ví dụ Minh Anh). Xóa trước khi lọc từ.
    blocked = sorted(
        {unicodedata.normalize("NFKC", s).casefold().strip() for s in private_values if s},
        key=len,
        reverse=True,
    )

    def extract(value: str | None) -> str:
        text = unicodedata.normalize("NFKC", value or "").casefold()
        text = " ".join(text.split())
        for phrase in blocked:
            if phrase:
                text = text.replace(phrase, " ")
        return _academic_text(text)

    return extract


def _academic_text(value: str) -> str:
    if not value:
        return ""
    text = _CONTACT.sub(" ", value)
    result: list[str] = []
    previous = ""
    for token in _TOKEN.findall(text):
        if token in _TERMS:
            result.append(token)
        elif (
            token[0].isdigit()
            and len(token) <= 4
            and previous
            in {
                "tuần",
                "buổi",
                "bài",
                "lớp",
                "điểm",
                "đạt",
                "band",
                "bậc",
                "phần",
                "chương",
                "–",
                "-",
            }
        ):
            result.append(token)
        elif token in {"–", "-"} and previous and previous[0].isdigit():
            result.append("đến")
        previous = token
    return " ".join(result)
