from pathlib import Path
import fitz
R=Path(__file__).resolve().parents[1];src=fitz.open(R/'AI控制器-模块原理图-R2.pdf');out=fitz.open();h=src[0].rect.height
areas=[('总览',80,3900,3280,450),('主控',80,1000,3120,2200),('姿态',1000,2000,3120,2400),('麦克风',2000,2900,3120,2400),('功放',2900,3900,3120,2400),('USB与充电',80,1000,2250,1050),('升降压',1000,2000,2250,1050),('马达',2000,2900,2250,1300),('按键',2900,3900,2250,1050),('接口说明',80,3900,950,450)]
for title,l,r,t,b in areas:
 clip=fitz.Rect(l*.72+3.24,h-3.24-t*.72,r*.72+3.24,h-3.24-b*.72);page=out.new_page(width=842,height=595);page.show_pdf_page(fitz.Rect(20,20,822,575),src,0,clip=clip)
out.set_toc([[1,title,i+1]for i,(title,*_)in enumerate(areas)]);out.save(R/'AI控制器-R2-分模块审阅册.pdf');out[6].get_pixmap(matrix=fitz.Matrix(1.5,1.5)).save(str(R/'sources/模块审阅册-升降压预览.png'));print('pages',len(out))
