import re,sys
R=sys.argv[1]
def defs(path):
    """top-level definitions of a file, verbatim: (name, text)"""
    lines=open(path).read().split('\n')
    out=[];i=0
    while i<len(lines):
        m=re.match(r'^(?:pub |priv )?(?:fn|struct|enum|const|test)\s+([A-Za-z_][\w.]*)',lines[i])
        if not m: i+=1; continue
        j=i
        while j>0 and (lines[j-1].startswith('@') or lines[j-1].startswith('///')): j-=1
        if lines[i].rstrip().endswith('{'):
            k=i+1
            while lines[k]!='}': k+=1
        else:
            k=i
            while k+1<len(lines) and (lines[k+1].startswith(' ') or lines[k+1].startswith(']')): k+=1
        out.append((m.group(1),'\n'.join(lines[j:k+1])))
        i=k+1
    return out
want={
 'src/storage/storage.blood':None,
 'src/storage/storage_cleanup.blood':None,
 'src/storage/uninstall.blood':['UninstallStatus','UNINSTALL_MAX_ITEMS','UninstallItem','UninstallState','UninstallDone','uninstall_format_bytes','UninstallState.accept_scan','UninstallState.uses_brew','UninstallState.checked_stats','UninstallState.row_count','UninstallState.row','UninstallState.toggle_at','UninstallState.toggle_all','UninstallState.can_commit','UninstallState.encode_selection'],
 'src/storage/view_uninstall.blood':['uninstall_has_detail','uninstall_summary','uninstall_detail','uninstall_commit_label_for','uninstall_commit_label','uninstall_row_label','uninstall_row_kind','uninstall_row_size'],
 'src/storage/app_uninstall.blood':['uninstall_result_message'],
 'src/views/view_primitives.blood':['format_u64_commas'],
 'src/input/text.blood':['tsv_unescape','bytes_into_str'],
 'src/platform.blood':['Platform'],
}
out=['namespace switchblade']
for f,names in want.items():
    got=defs(R+'/'+f)
    for n,t in got:
        if names is None:
            if n=='storage_demo': continue
            out.append(t)
        elif n in names: out.append(t)
    if names:
        missing=set(names)-{n for n,_ in got}
        assert not missing,(f,missing)
    # impl blocks and platform methods
    if f=='src/platform.blood':
        out+= [t for n,t in got if n.startswith('Platform.')]
print('\n\n'.join(out))
