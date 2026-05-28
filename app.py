from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os

app = Flask(__name__)
app.secret_key = 'chave_super_secreta_e_segura_do_staycozy'

base_dir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{os.path.join(base_dir, "database.db")}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Pasta de uploads local para fotos de imóveis e de usuários
UPLOAD_FOLDER = os.path.join(base_dir, 'static', 'uploads')
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

db = SQLAlchemy(app)

# ==========================================
# MODELOS DO BANCO DE DADOS (TABELAS)
# ==========================================

class Usuario(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    senha_hash = db.Column(db.String(255), nullable=False)
    tipo = db.Column(db.String(20), default='cliente')
    foto_perfil = db.Column(db.String(500), default='uploads/default_user.jpg') # Foto local do usuário

class Imovel(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(150), nullable=False)
    descricao = db.Column(db.Text, nullable=True)
    preco_noite = db.Column(db.Float, nullable=False)
    localizacao = db.Column(db.String(100), nullable=False)
    imagem_url = db.Column(db.String(500), nullable=True) # Foto local do imóvel
    cor_placeholder = db.Column(db.String(20), default='blue')
    avaliacoes = db.relationship('Avaliacao', backref='imovel', lazy=True)

class Favorito(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    imovel_id = db.Column(db.Integer, db.ForeignKey('imovel.id'), nullable=False)
    imovel = db.relationship('Imovel', backref='favoritos_usuario')

class Avaliacao(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nota = db.Column(db.Integer, nullable=False)
    comentario = db.Column(db.Text, nullable=True)
    usuario_nome = db.Column(db.String(100), nullable=False)
    imovel_id = db.Column(db.Integer, db.ForeignKey('imovel.id'), nullable=False)

# ==========================================
# ROTAS DE AUTENTICAÇÃO (CADASTRO / LOGIN)
# ==========================================

@app.route('/cadastro', methods=['GET', 'POST'])
def cadastro():
    if request.method == 'POST':
        nome = request.form.get('nome')
        email = request.form.get('email')
        senha = request.form.get('senha')
        tipo = request.form.get('tipo', 'cliente')

        if Usuario.query.filter_by(email=email).first():
            return "Erro: Este email já está cadastrado!"

        # Define imagem padrão caso não faça upload no início
        novo_usuario = Usuario(
            nome=nome, 
            email=email, 
            senha_hash=generate_password_hash(senha), 
            tipo=tipo,
            foto_perfil="uploads/default_user.jpg"
        )
        db.session.add(novo_usuario)
        db.session.commit()
        return redirect(url_for('login'))
    return render_template('cadastro.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        senha = request.form.get('senha')
        usuario = Usuario.query.filter_by(email=email).first()

        if usuario and check_password_hash(usuario.senha_hash, senha):
            session['usuario_id'] = usuario.id
            session['usuario_nome'] = usuario.nome
            session['usuario_email'] = usuario.email
            session['usuario_tipo'] = usuario.tipo
            return redirect(url_for('dashboard'))
        else:
            return "Erro: Email ou senha incorretos!"
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('dashboard'))

# ==========================================
# ROTAS DE NEGÓCIO (PUBLICAR, SALVAR, AVALIAR)
# ==========================================

@app.route('/publicar', methods=['GET', 'POST'])
def publicar():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        titulo = request.form.get('titulo')
        localizacao = request.form.get('localizacao')
        descricao = request.form.get('descricao')
        preco = float(request.form.get('preco'))
        
        arquivo_foto = request.files.get('imagem_url')
        nome_imagem_banco = None

        if arquivo_foto and arquivo_foto.filename != '':
            nome_arquivo_seguro = secure_filename(arquivo_foto.filename)
            caminho_salvamento = os.path.join(app.config['UPLOAD_FOLDER'], nome_arquivo_seguro)
            arquivo_foto.save(caminho_salvamento)
            nome_imagem_banco = f"uploads/{nome_arquivo_seguro}"

        novo_imovel = Imovel(
            titulo=titulo,
            localizacao=localizacao,
            imagem_url=nome_imagem_banco if nome_imagem_banco else "uploads/default.jpg",
            descricao=descricao,
            preco_noite=preco,
            cor_placeholder="#113360"
        )
        db.session.add(novo_imovel)
        db.session.commit()
        return redirect(url_for('dashboard'))

    return render_template('publicar.html')

@app.route('/salvar/<int:imovel_id>')
def salvar_imovel(imovel_id):
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
    
    usuario_id = session['usuario_id']
    ja_salvo = Favorito.query.filter_by(usuario_id=usuario_id, imovel_id=imovel_id).first()
    
    if not ja_salvo:
        novo_favorito = Favorito(usuario_id=usuario_id, imovel_id=imovel_id)
        db.session.add(novo_favorito)
        db.session.commit()
        
    return redirect(url_for('perfil_consumidor'))

@app.route('/avaliar/<int:imovel_id>', methods=['POST'])
def avaliar_imovel(imovel_id):
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
        
    nota = request.form.get('nota')
    comentario = request.form.get('comentario')
    
    nova_avaliacao = Avaliacao(
        nota=int(nota),
        comentario=comentario,
        usuario_nome=session['usuario_nome'],
        imovel_id=imovel_id
    )
    db.session.add(nova_avaliacao)
    db.session.commit()
    return redirect(url_for('dashboard'))

# ==========================================
# ROTAS DO PERFIL DO USUÁRIO
# ==========================================

@app.route('/perfil')
def perfil_consumidor():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
        
    usuario = Usuario.query.get(session['usuario_id'])
    meus_favoritos = Favorito.query.filter_by(usuario_id=session['usuario_id']).all()
    return render_template('perfil.html', usuario=usuario, favoritos=meus_favoritos)

@app.route('/perfil/editar', methods=['POST'])
def editar_perfil():
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
        
    usuario = Usuario.query.get(session['usuario_id'])
    arquivo_foto = request.files.get('foto_perfil')
    
    if arquivo_foto and arquivo_foto.filename != '':
        nome_arquivo_seguro = secure_filename(f"user_{usuario.id}_{arquivo_foto.filename}")
        caminho_salvamento = os.path.join(app.config['UPLOAD_FOLDER'], nome_arquivo_seguro)
        arquivo_foto.save(caminho_salvamento)
        
        usuario.foto_perfil = f"uploads/{nome_arquivo_seguro}"
        db.session.commit()
        
    return redirect(url_for('perfil_consumidor'))

@app.route('/comprar/<int:imovel_id>')
def comprar_imovel(imovel_id):
    if 'usuario_id' not in session:
        return redirect(url_for('login'))
    imovel = Imovel.query.get_or_404(imovel_id)
    return f"<h1>Sucesso! Você solicitou a reserva/compra do {imovel.titulo}.</h1><a href='/'>Voltar</a>"

# ==========================================
# NAVEGAÇÃO PRINCIPAL (DASHBOARD)
# ==========================================

@app.route('/')
@app.route('/dashboard')
def dashboard():
    busca = request.args.get('search')
    if busca:
        imoveis = Imovel.query.filter(
            (Imovel.titulo.like(f"%{busca}%")) | 
            (Imovel.descricao.like(f"%{busca}%")) | 
            (Imovel.localizacao.like(f"%{busca}%"))
        ).all()
    else:
        imoveis = Imovel.query.all()
        
    return render_template('dashboard.html', imoveis=imoveis)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)