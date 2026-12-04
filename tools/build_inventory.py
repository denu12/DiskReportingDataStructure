"""Inventory every declared applicable native dispatch, without launching it."""
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
import tempfile

def inventory(square):
    import startup_audit as audit
    counts=Counter(); units={}
    args=SimpleNamespace(square=Path(square),data_root=audit.ROOT/'data',square_data_root=Path(square)/'data',geometry=None,campaign=None,case=None,algorithm=None)
    with tempfile.TemporaryDirectory(prefix='drr-build-inventory-') as tmp:
        for key,instance,root,data,sq in audit.inputs(args):
            identity=(key['geometry'],key['algorithm_variant'],key['dimension'],key['backend_profile'])
            counts[identity]+=3
            if identity in units:continue
            row=dict(geometry=identity[0],algorithm_variant=identity[1],dimension=identity[2],backend_profile=identity[3])
            try:
                cmd=audit.runner.command(identity[1],identity[2],Path('/ORIGINAL_INPUT'),Path(tmp),audit.ROOT/'build',True,startup=True) if identity[0]=='disk' else [str(root/'build'/('square_'+sq[identity[1]][0])),'/ORIGINAL_INPUT',identity[1],'--bench']
                row['command_template']=cmd;row['executable_exists']=Path(cmd[0]).is_file()
                if row['executable_exists']:
                    row['binary_sha256']=audit.digest(cmd[0]);row['startup_marker_present']=audit.hook_present(cmd[0]) or len(cmd)>1 and cmd[1].endswith(('python_check.py','postgres_check.py')) and 'native_audit.Probe' in Path(cmd[1]).read_text()
                else:row['startup_marker_present']=False
            except (OSError,ValueError,KeyError) as exc:row.update(executable_exists=False,startup_marker_present=False,detail=str(exc))
            units[identity]=row
    rows=[dict(row,scheduled_slots=counts[key]) for key,row in units.items()]
    return dict(units=rows,scheduled_slots=sum(counts.values()),missing_executable_units=sum(not r['executable_exists'] for r in rows),missing_hook_units=sum(not r['startup_marker_present'] for r in rows))
