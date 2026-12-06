"""Read installed game resources lazily. No game images belong in the release."""
from pathlib import Path
import os,json,hashlib,tempfile,threading
from native_catalog import NativeCatalog

_cache_lock=threading.Lock()

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest().upper()

def catalog(game_root: Path):
    path=game_root/'infalsus_Data/StreamingAssets/aa/catalog.bin'
    index=NativeCatalog.from_file(path);catalog_hash=sha(path)
    cache=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'SPCConverter NEW Demo'/'background-cache'/catalog_hash
    rows=[]
    for key in index.keys:
        if not isinstance(key,str) or not key.startswith('Assets/Images/Game/Backgrounds/BGV2/') or not key.endswith('.mat'):continue
        loc=index.locate(key)[0]
        if loc['resourceType']!='UnityEngine.Material':continue
        bundle=index.main_bundle(loc)['primaryKey']
        if Path(bundle).name!=bundle or not bundle.endswith('.bundle'):continue
        identity=hashlib.sha256(key.encode()).hexdigest()[:20]
        info={'name':Path(key).stem,'source_material':key,'internal_id':loc['internalId'],'bundle':bundle,'catalog_sha256':catalog_hash}
        rows.append((info['name']+'（静态底图）',cache/(identity+'.png'),info))
    return sorted(rows,key=lambda r:r[0].casefold())

def extract(game_root: Path,row):
    import UnityPy
    name,target,info=row
    game_catalog=game_root/'infalsus_Data/StreamingAssets/aa/catalog.bin'
    if sha(game_catalog)!=info['catalog_sha256']:raise ValueError('游戏资源目录已变化，请重新打开背景选择器。')
    bundle=game_catalog.parent/'StandaloneWindows64'/info['bundle'];bundle_sha=sha(bundle);receipt=target.with_suffix('.json')
    with _cache_lock:
        if target.is_file() and receipt.is_file():
            try:
                previous=json.loads(receipt.read_text(encoding='utf-8'))
                if previous['bundle_sha256']==bundle_sha and previous['image_sha256']==sha(target):return target
            except (OSError,ValueError,KeyError):pass
        env=UnityPy.load(str(bundle));material=env.container[info['internal_id']]
        if material.type.name!='Material':raise ValueError('所选资源不是背景材质。')
        tree=material.read_typetree();props=dict(tree['m_SavedProperties']['m_TexEnvs']);ref=props.get('_MainTex',{}).get('m_Texture',{})
        if ref.get('m_FileID')!=0 or not ref.get('m_PathID'):raise ValueError('此背景没有可独立读取的静态底图。')
        reader=next((obj for obj in env.objects if obj.type.name=='Texture2D' and obj.path_id==ref['m_PathID']),None)
        if reader is None:raise ValueError('背景材质没有对应的 Texture2D。')
        texture=reader.read();image=texture.image
        if image.width<512 or image.height<256:raise ValueError('此资源不适合作为背景静态底图。')
        target.parent.mkdir(parents=True,exist_ok=True)
        handle=tempfile.NamedTemporaryFile(prefix='bg-',suffix='.png',dir=target.parent,delete=False);temp=Path(handle.name);handle.close()
        try:
            image.save(temp);os.replace(temp,target)
        finally:temp.unlink(missing_ok=True)
        data={**info,'bundle_sha256':bundle_sha,'image_sha256':sha(target),'texture_path_id':ref['m_PathID'],'width':image.width,'height':image.height}
        temp_receipt=receipt.with_suffix('.tmp');temp_receipt.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(temp_receipt,receipt)
        return target
