from catalog import pg,identity,re,sys,json
def resolve(value):
    fid=value if re.fullmatch('[a-f0-9]{64}',value) else identity(value)
    sql="""select jsonb_build_object('frame',row_to_json(f),'references',(select jsonb_agg(l) from inventory.reconciled l where l.id=f.id))
    from inventory.frames f where f.id='%s' or f.sha='%s' limit 100"""%(fid,fid)
    return [json.loads(row) for row in pg(sql).splitlines()]
if __name__=='__main__':
    print(json.dumps(resolve(sys.argv[1]),ensure_ascii=False))
