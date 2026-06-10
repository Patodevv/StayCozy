from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
import json

app = Flask(__name__)
app.secret_key = 'chave_super_secreta_e_segura_do_staycozy'

# ==========================================
# CONFIGURAÇÃO DO BANCO DE DADOS (SQLite)
# ==========================================

base_dir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{os.path.join(base_dir, "database.db")}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# ==========================================
# CONFIGURAÇÃO DE UPLOADS LOCAIS
# ==========================================

UPLOAD_FOLDER = os.path.join(base_dir, 'static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp', 'gif'}

db = SQLAlchemy(app)

# ==========================================
# HELPER: UPLOAD LOCAL
# ==========================================

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def upload_imagem(arquivo, prefixo='file'):
    """Salva o arquivo localmente e retorna o caminho relativo (uploads/nome)."""
    if not arquivo or arquivo.filename == '':
        return None
    if not allowed_file(arquivo.filename):
        return None
    nome_seguro = secure_filename(f"{prefixo}_{arquivo.filename}")
    arquivo.save(os.path.join(app.config['UPLOAD_FOLDER'], nome_seguro))
    return f'uploads/{nome_seguro}'

# ==========================================
# MODELOS DO BANCO DE DADOS
# ==========================================

class Usuario(db.Model):
    id            = db.Column(db.Integer, primary_key=True)
    nome          = db.Column(db.String(100), nullable=False)
    username      = db.Column(db.String(50), nullable=True)
    email         = db.Column(db.String(100), unique=True, nullable=False)
    telefone      = db.Column(db.String(20), nullable=True)
    senha_hash    = db.Column(db.String(255), nullable=False)
    tipo          = db.Column(db.String(20), default='cliente')
    foto_perfil   = db.Column(db.String(500), default='uploads/default_user.jpg')
    bio           = db.Column(db.Text, nullable=True)
    localizacao   = db.Column(db.String(100), nullable=True)

class Imovel(db.Model):
    id              = db.Column(db.Integer, primary_key=True)
    titulo          = db.Column(db.String(150), nullable=False)
    descricao       = db.Column(db.Text, nullable=True)
    preco_noite     = db.Column(db.Float, nullable=False)
    localizacao     = db.Column(db.String(100), nullable=False)
    tipo            = db.Column(db.String(50), nullable=True)
    hospedes        = db.Column(db.Integer, default=1)
    quartos         = db.Column(db.Integer, default=1)
    banheiros       = db.Column(db.Integer, default=1)
    status          = db.Column(db.String(20), default='available')
    comodidades     = db.Column(db.Text, nullable=True)   # JSON string
    imagem_url      = db.Column(db.String(500), nullable=True)
    imagens_extras  = db.Column(db.Text, nullable=True)   # JSON string com lista de caminhos
    cor_placeholder = db.Column(db.String(20), default='#113360')
    usuario_id      = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=True)
    avaliacoes      = db.relationship('Avaliacao', backref='imovel', lazy=True, cascade='all, delete-orphan')

class Favorito(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    imovel_id  = db.Column(db.Integer, db.ForeignKey('imovel.id'), nullable=False)
    imovel     = db.relationship('Imovel', backref='favoritos_usuario')

class Avaliacao(db.Model):
    id           = db.Column(db.Integer, primary_key=True)
    nota         = db.Column(db.Integer, nullable=False)
    comentario   = db.Column(db.Text, nullable=True)
    usuario_nome = db.Column(db.String(100), nullable=False)
    imovel_id    = db.Column(db.Integer, db.ForeignKey('imovel.id'), nullable=False)

class Reserva(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    imovel_id  = db.Column(db.Integer, db.ForeignKey('imovel.id'), nullable=False)
    checkin    = db.Column(db.String(20), nullable=False)
    checkout   = db.Column(db.String(20), nullable=False)
    hospedes   = db.Column(db.Integer, default=1)
    total      = db.Column(db.Float, nullable=False)
    status     = db.Column(db.String(20), default='pendente')
    imovel     = db.relationship('Imovel', backref='reservas')
    usuario    = db.relationship('Usuario', backref='reservas')

# ==========================================
# ROTAS DE AUTENTICAÇÃO
# ==========================================

@app.route('/cadastro', methods=['GET', 'POST'])
def cadastro():
    if request.method == 'POST':
        nome     = request.form.get('nome')
        email    = request.form.get('email')
        senha    = request.form.get('senha')
        telefone = request.form.get('telefone')
        tipo     = request.form.get('tipo', 'cliente')

        if Usuario.query.filter_by(email=email).first():
            flash('Este email já está cadastrado!', 'error')
            return render_template('cadastro.html')

        novo_usuario = Usuario(
            nome=nome,
            email=email,
            telefone=telefone,
            senha_hash=generate_password_hash(senha),
            tipo=tipo,
            foto_perfil='uploads/default_user.jpg'
        )
        db.session.add(novo_usuario)
        db.session.commit()
        flash('Cadastro realizado com sucesso! Faça login.', 'success')
        return redirect(url_for('login'))
    return render_template('cadastro.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email   = request.form.get('email')
        senha   = request.form.get('senha')
        usuario = Usuario.query.filter_by(email=email).first()

        if usuario and check_password_hash(usuario.senha_hash, senha):
            session['usuario_id']    = usuario.id
            session['usuario_nome']  = usuario.nome
            session['usuario_email'] = usuario.email
            session['usuario_tipo']  = usuario.tipo
            session['usuario_foto']  = usuario.foto_perfil
            return redirect(url_for('dashboard'))
        else:
            flash('Email ou senha incorretos!', 'error')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('dashboard'))

# ==========================================
# ROTAS DE NEGÓCIO
# ==========================================

@app.route('/publicar', methods=['GET', 'POST'])
def publicar():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        titulo      = request.form.get('titulo')
        localizacao = request.form.get('localizacao')
        descricao   = request.form.get('descricao')
        preco       = float(request.form.get('preco') or 0)
        tipo        = request.form.get('tipo', '')
        hospedes    = int(request.form.get('hospedes') or 1)
        quartos     = int(request.form.get('quartos') or 1)
        banheiros   = int(request.form.get('banheiros') or 1)
        status      = request.form.get('status', 'available')
        comodidades = request.form.getlist('comodidades')

        arquivos    = request.files.getlist('fotos')
        caminhos    = []

        for arquivo in arquivos[:10]:
            caminho = upload_imagem(arquivo, prefixo=f"imovel_{session['usuario_id']}")
            if caminho:
                caminhos.append(caminho)

        imagem_principal = caminhos[0] if caminhos else 'uploads/default.jpg'
        imagens_extras   = json.dumps(caminhos[1:]) if len(caminhos) > 1 else '[]'

        novo_imovel = Imovel(
            titulo=titulo,
            localizacao=localizacao,
            imagem_url=imagem_principal,
            imagens_extras=imagens_extras,
            descricao=descricao,
            preco_noite=preco,
            tipo=tipo,
            hospedes=hospedes,
            quartos=quartos,
            banheiros=banheiros,
            status=status,
            comodidades=json.dumps(comodidades),
            cor_placeholder='#113360',
            usuario_id=session['usuario_id']
        )
        db.session.add(novo_imovel)
        db.session.commit()
        flash('Imóvel publicado com sucesso!', 'success')
        return redirect(url_for('dashboard'))

    return render_template('publicar.html')


@app.route('/imovel/<int:imovel_id>/editar', methods=['GET', 'POST'])
def editar_imovel(imovel_id):
    """Permite ao anfitrião editar as informações do seu imóvel."""
    if 'usuario_id' not in session:
        return redirect(url_for('login'))

    imovel = Imovel.query.get_or_404(imovel_id)

    if imovel.usuario_id != session['usuario_id']:
        flash('Você não tem permissão para editar este imóvel.', 'error')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        imovel.titulo      = request.form.get('titulo', imovel.titulo)
        imovel.localizacao = request.form.get('localizacao', imovel.localizacao)
        imovel.descricao   = request.form.get('descricao', imovel.descricao)
        imovel.preco_noite = float(request.form.get('preco') or imovel.preco_noite)
        imovel.tipo        = request.form.get('tipo', imovel.tipo)
        imovel.hospedes    = int(request.form.get('hospedes') or imovel.hospedes)
        imovel.quartos     = int(request.form.get('quartos') or imovel.quartos)
        imovel.banheiros   = int(request.form.get('banheiros') or imovel.banheiros)
        imovel.status      = request.form.get('status', imovel.status)
        imovel.comodidades = json.dumps(request.form.getlist('comodidades'))

        # Novas fotos só substituem se enviadas
        arquivos = request.files.getlist('fotos')
        arquivos_validos = [f for f in arquivos if f and f.filename != '']
        if arquivos_validos:
            caminhos_novos = []
            for arquivo in arquivos_validos[:10]:
                caminho = upload_imagem(arquivo, prefixo=f"imovel_{session['usuario_id']}")
                if caminho:
                    caminhos_novos.append(caminho)
            if caminhos_novos:
                imovel.imagem_url     = caminhos_novos[0]
                imovel.imagens_extras = json.dumps(caminhos_novos[1:])

        db.session.commit()
        flash('Imóvel atualizado com sucesso!', 'success')
        return redirect(url_for('imovel_detalhe', imovel_id=imovel_id))

    comodidades_atuais = json.loads(imovel.comodidades) if imovel.comodidades else []
    return render_template('editar_imovel.html', imovel=imovel, comodidades_atuais=comodidades_atuais)


@app.route('/imovel/<int:imovel_id>/apagar', methods=['POST'])
def apagar_imovel(imovel_id):
    """Permite ao anfitrião apagar definitivamente seu imóvel."""
    if 'usuario_id' not in session:
        return redirect(url_for('login'))

    imovel = Imovel.query.get_or_404(imovel_id)

    if imovel.usuario_id != session['usuario_id']:
        flash('Você não tem permissão para apagar este imóvel.', 'error')
        return redirect(url_for('dashboard'))

    Favorito.query.filter_by(imovel_id=imovel_id).delete()
    Reserva.query.filter_by(imovel_id=imovel_id).delete()
    Avaliacao.query.filter_by(imovel_id=imovel_id).delete()
    db.session.expire_all()
    db.session.delete(imovel)
    db.session.commit()
    flash('Imóvel apagado com sucesso.', 'info')
    return redirect(url_for('perfil_consumidor'))


@app.route('/salvar/<int:imovel_id>')
def salvar_imovel(imovel_id):
    if 'usuario_id' not in session:
        return redirect(url_for('login'))

    usuario_id = session['usuario_id']
    ja_salvo   = Favorito.query.filter_by(usuario_id=usuario_id, imovel_id=imovel_id).first()

    if not ja_salvo:
        db.session.add(Favorito(usuario_id=usuario_id, imovel_id=imovel_id))
        db.session.commit()
        flash('Imóvel salvo nos favoritos!', 'success')
    else:
        db.session.delete(ja_salvo)
        db.session.commit()
        flash('Imóvel removido dos favoritos.', 'info')

    return redirect(request.referrer or url_for('perfil_consumidor'))


@app.route('/avaliar/<int:imovel_id>', methods=['POST'])
def avaliar_imovel(imovel_id):
    if 'usuario_id' not in session:
        return redirect(url_for('login'))

    db.session.add(Avaliacao(
        nota=int(request.form.get('nota')),
        comentario=request.form.get('comentario'),
        usuario_nome=session['usuario_nome'],
        imovel_id=imovel_id
    ))
    db.session.commit()
    flash('Avaliação enviada!', 'success')
    return redirect(url_for('imovel_detalhe', imovel_id=imovel_id))


@app.route('/reservar/<int:imovel_id>', methods=['POST'])
def reservar_imovel(imovel_id):
    if 'usuario_id' not in session:
        return redirect(url_for('login'))

    Imovel.query.get_or_404(imovel_id)
    db.session.add(Reserva(
        usuario_id=session['usuario_id'],
        imovel_id=imovel_id,
        checkin=request.form.get('checkin'),
        checkout=request.form.get('checkout'),
        hospedes=int(request.form.get('hospedes', 1)),
        total=float(request.form.get('total', 0)),
        status='confirmada'
    ))
    db.session.commit()
    flash('Reserva realizada com sucesso!', 'success')
    return redirect(url_for('perfil_consumidor'))


@app.route('/reserva/<int:reserva_id>/cancelar', methods=['POST'])
def cancelar_reserva(reserva_id):
    if 'usuario_id' not in session:
        return redirect(url_for('login'))

    reserva = Reserva.query.get_or_404(reserva_id)

    if reserva.usuario_id != session['usuario_id']:
        flash('Você não tem permissão para cancelar esta reserva.', 'error')
        return redirect(url_for('perfil_consumidor'))

    if reserva.status == 'cancelada':
        flash('Esta reserva já foi cancelada.', 'info')
        return redirect(url_for('perfil_consumidor'))

    reserva.status = 'cancelada'
    db.session.commit()
    flash('Reserva cancelada com sucesso.', 'info')
    return redirect(url_for('perfil_consumidor'))

# ==========================================
# PERFIL DO USUÁRIO
# ==========================================

@app.route('/perfil')
def perfil_consumidor():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))

    usuario         = Usuario.query.get(session['usuario_id'])
    meus_favoritos  = Favorito.query.filter_by(usuario_id=session['usuario_id']).all()
    minhas_reservas = Reserva.query.filter_by(usuario_id=session['usuario_id']).all()
    meus_imoveis    = Imovel.query.filter_by(usuario_id=session['usuario_id']).all()
    return render_template('perfil.html', usuario=usuario, favoritos=meus_favoritos,
                           reservas=minhas_reservas, meus_imoveis=meus_imoveis)


@app.route('/perfil/editar', methods=['POST'])
def editar_perfil():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))

    usuario = Usuario.query.get(session['usuario_id'])

    usuario.nome        = request.form.get('nome', usuario.nome)
    usuario.username    = request.form.get('username', usuario.username)
    usuario.email       = request.form.get('email', usuario.email)
    usuario.telefone    = request.form.get('telefone', usuario.telefone)
    usuario.bio         = request.form.get('bio', usuario.bio)
    usuario.localizacao = request.form.get('localizacao', usuario.localizacao)

    nova_senha = request.form.get('nova_senha')
    if nova_senha and nova_senha.strip():
        usuario.senha_hash = generate_password_hash(nova_senha)

    arquivo_foto = request.files.get('foto_perfil')
    if arquivo_foto and arquivo_foto.filename != '' and allowed_file(arquivo_foto.filename):
        nome_seguro = secure_filename(f"user_{usuario.id}_{arquivo_foto.filename}")
        arquivo_foto.save(os.path.join(app.config['UPLOAD_FOLDER'], nome_seguro))
        usuario.foto_perfil = f'uploads/{nome_seguro}'

    db.session.commit()
    session['usuario_nome'] = usuario.nome
    session['usuario_foto'] = usuario.foto_perfil
    flash('Perfil atualizado com sucesso!', 'success')
    return redirect(url_for('perfil_consumidor'))


@app.route('/perfil/excluir', methods=['POST'])
def excluir_conta():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))

    usuario = Usuario.query.get(session['usuario_id'])
    db.session.delete(usuario)
    db.session.commit()
    session.clear()
    flash('Conta excluída.', 'info')
    return redirect(url_for('dashboard'))

# ==========================================
# DETALHE DO IMÓVEL
# ==========================================

@app.route('/imovel/<int:imovel_id>')
def imovel_detalhe(imovel_id):
    imovel         = Imovel.query.get_or_404(imovel_id)
    anfitriao      = Usuario.query.get(imovel.usuario_id) if imovel.usuario_id else None
    avaliacoes     = Avaliacao.query.filter_by(imovel_id=imovel_id).all()
    media          = round(sum(a.nota for a in avaliacoes) / len(avaliacoes), 1) if avaliacoes else 0
    imagens_extras = json.loads(imovel.imagens_extras) if imovel.imagens_extras else []
    comodidades    = json.loads(imovel.comodidades) if imovel.comodidades else []

    is_favorito = False
    if 'usuario_id' in session:
        is_favorito = bool(Favorito.query.filter_by(
            usuario_id=session['usuario_id'], imovel_id=imovel_id).first())

    eh_dono = session.get('usuario_id') == imovel.usuario_id

    return render_template('imovel_detalhe.html',
        imovel=imovel,
        anfitriao=anfitriao,
        avaliacoes=avaliacoes,
        media=media,
        imagens_extras=imagens_extras,
        comodidades=comodidades,
        is_favorito=is_favorito,
        eh_dono=eh_dono
    )

# ==========================================
# DASHBOARD
# ==========================================

@app.route('/')
@app.route('/dashboard')
def dashboard():
    busca = request.args.get('search', '').strip()
    if busca:
        imoveis = Imovel.query.filter(
            (Imovel.titulo.like(f'%{busca}%')) |
            (Imovel.descricao.like(f'%{busca}%')) |
            (Imovel.localizacao.like(f'%{busca}%'))
        ).all()
    else:
        imoveis = Imovel.query.all()

    return render_template('dashboard.html', imoveis=imoveis, busca=busca)

# ==========================================
# INICIALIZAÇÃO
# ==========================================

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)