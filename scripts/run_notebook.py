"""从题目目录启动新的 Jupyter 内核，顺序执行并保存所有输出。"""
from pathlib import Path
import os
import sys
import tempfile
import nbformat
from nbclient import NotebookClient
from jupyter_client.kernelspec import KernelSpecManager
import json

def main():
    root=Path(__file__).resolve().parents[1]
    os.chdir(root)
    target=next(root.glob('*.ipynb'))
    with tempfile.TemporaryDirectory(prefix='econ-notebook-') as tmp:
        # 将运行时缓存与内核配置隔离，保证复跑时只使用当前 Python。
        for name in ['JUPYTER_RUNTIME_DIR','IPYTHONDIR','MPLCONFIGDIR']:
            path=Path(tmp)/name
            path.mkdir()
            os.environ[name]=str(path)
        kernelroot=Path(tmp)/'kernels'
        spec=kernelroot/'course-python'
        spec.mkdir(parents=True)
        (spec/'kernel.json').write_text(json.dumps({'argv':[sys.executable,'-m','ipykernel_launcher','-f','{connection_file}'],
            'display_name':'Course Python','language':'python'}),encoding='utf8')
        from jupyter_client import AsyncKernelManager
        km=AsyncKernelManager(kernel_name='course-python',kernel_spec_manager=KernelSpecManager(kernel_dirs=[str(kernelroot)]))
        doc=nbformat.read(target,4)
        client=NotebookClient(doc,km=km,timeout=180,resources={'metadata':{'path':str(root)}})
        try:
            client.execute(cleanup_kc=True)
        finally:
            if km.has_kernel:
                import asyncio
                asyncio.run(km.shutdown_kernel(now=True))
        nbformat.write(doc,target)
    print(f'{target.name}：{sum(c.cell_type=="code" for c in doc.cells)} 个代码单元执行完成。')
if __name__=='__main__':
    main()
