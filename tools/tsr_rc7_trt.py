"""Private static FP16 engine. Export and build are separate low-memory processes."""
from pathlib import Path
import argparse
import json
import os
import numpy as np
from tsr_country import digest
from tsr_mining import CLASSES
from tsr_rc3_local import local_root
from tsr_rc5_detector import config,write,RESERVE
from tsr_training_guard import training_lease
from tsr_v3_mine import free
from tsr_cascade import RC7

SIDE=960
TRT="10.6.0"
VERSION="tsr-trt-1.0-rc7"


def student(directory,smoke=False):
    meta=json.loads((directory/"trained.json").read_bytes())
    file=directory/"fit/weights/best.pt"
    if (meta["version"]!=RC7 or meta["mode"]!=("cpu" if smoke else "fit")
            or meta["best"]!=digest(file) or meta["pin"]!=digest(directory/"pin.json")):
        raise ValueError("unverified distilled model")
    return file


def pytorch(file,device):
    from ultralytics.nn.tasks import load_checkpoint
    net,_=load_checkpoint(str(file),device=device,fuse=True)
    if list(net.names.values())!=list(CLASSES) or list(net.stride.tolist())!=[8,16,32]:
        raise ValueError("wrong student class or scale")
    net.eval().float()
    head=net.model[-1]
    head.export=True
    head.format="onnx"
    head.dynamic=False
    return net


def export(file,out,smoke):
    import torch
    import onnx
    import onnxruntime as ort
    torch.set_num_threads(2)
    model=pytorch(file,"cpu")
    sample=torch.rand(1,3,SIDE,SIDE,generator=torch.Generator().manual_seed(42))
    target=out/"student.onnx"
    with torch.no_grad():
        golden=model(sample).cpu().numpy()
        torch.onnx.export(model,sample,str(target),opset_version=17,input_names=["images"],
                          output_names=["detections"],do_constant_folding=True)
    onnx.checker.check_model(str(target))
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=2
    session=ort.InferenceSession(str(target),opts,providers=["CPUExecutionProvider"])
    actual,=session.run(None,{"images":sample.numpy()})
    if not np.allclose(actual,golden,atol=.003,rtol=.0002):
        raise ValueError("ONNX numerical check failed")
    write(out/"onnx.json",dict(weight=digest(file),onnx=digest(target),shape=list(actual.shape),
                         version=VERSION,smoke=smoke,maximum_error=float(np.max(np.abs(actual-golden)))))


def build(file,out):
    import torch
    import tensorrt as trt
    if not torch.cuda.is_available() or trt.__version__!=TRT:
        raise RuntimeError("unavailable TensorRT runtime")
    spec=json.loads((out/"onnx.json").read_bytes())
    onnx=out/"student.onnx"
    if spec["smoke"] or spec["weight"]!=digest(file) or spec["onnx"]!=digest(onnx):
        raise ValueError("export identity changed")
    with training_lease():
        if free()<9300:
            raise RuntimeError("insufficient builder headroom")
        log=trt.Logger(trt.Logger.WARNING)
        builder=trt.Builder(log)
        network=builder.create_network(0)
        parser=trt.OnnxParser(network,log)
        if not parser.parse(onnx.read_bytes()):
            raise ValueError(str([str(parser.get_error(i)) for i in range(parser.num_errors)]))
        if not builder.platform_has_fast_fp16 or network.num_inputs!=1 or network.num_outputs!=1:
            raise ValueError("unexpected TensorRT configuration")
        cfg=builder.create_builder_config()
        cfg.set_flag(trt.BuilderFlag.FP16)
        cfg.set_memory_pool_limit(trt.MemoryPoolType.WORKSPACE,768<<20)
        cfg.builder_optimization_level=2
        binary=builder.build_serialized_network(network,cfg)
        if not binary or free()<RESERVE:
            raise RuntimeError("TensorRT build failed or exceeded budget")
        with (out/"student.engine").open("xb") as f:
            f.write(binary)
        write(out/"engine.json",dict(**spec,engine=digest(out/"student.engine"),
              trt=TRT,gpu=torch.cuda.get_device_name(0),workspace_mib=768,validation_only=True))


class Plan:
    def __init__(self,folder,file):
        import tensorrt as trt
        import torch
        spec=json.loads((folder/"engine.json").read_bytes())
        if (spec["trt"]!=TRT or trt.__version__!=TRT or spec["gpu"]!=torch.cuda.get_device_name(0)
                or spec["weight"]!=digest(file) or spec["engine"]!=digest(folder/"student.engine")
                or spec["smoke"] or spec["version"]!=VERSION):
            raise ValueError("TensorRT identity mismatch")
        self.logger=trt.Logger(trt.Logger.WARNING)
        self.runtime=trt.Runtime(self.logger)
        self.engine=self.runtime.deserialize_cuda_engine((folder/"student.engine").read_bytes())
        if not self.engine:
            raise RuntimeError("TensorRT load failed")
        self.context=self.engine.create_execution_context()
        self.shape=tuple(spec["shape"])
        if (tuple(self.engine.get_tensor_shape("images"))!=(1,3,SIDE,SIDE)
                or tuple(self.engine.get_tensor_shape("detections"))!=self.shape
                or any(self.engine.get_tensor_dtype(n)!=trt.float32 for n in ("images","detections"))):
            raise ValueError("binding mismatch")

    def __call__(self,x):
        import torch
        if x.dtype!=torch.float32 or not x.is_cuda or not x.is_contiguous() or tuple(x.shape)!=(1,3,SIDE,SIDE):
            raise ValueError("expected static CUDA input")
        y=torch.empty(self.shape,dtype=x.dtype,device=x.device)
        if not (self.context.set_tensor_address("images",x.data_ptr())
                and self.context.set_tensor_address("detections",y.data_ptr())
                and self.context.execute_async_v3(torch.cuda.current_stream().cuda_stream)):
            raise RuntimeError("TensorRT enqueue failed")
        return y


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("op",choices=["export","build","smoke"])
    p.add_argument("student",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    file=student(local_root(a.student),a.op=="smoke")
    if a.out.name in ("",".","..") or a.out.is_symlink():
        raise ValueError("invalid plan folder")
    out=local_root(a.out.parent)/a.out.name
    out.mkdir(exist_ok=a.op=="build")
    config(out)
    if a.op=="build":
        build(file,out)
    else:
        export(file,out,a.op=="smoke")
